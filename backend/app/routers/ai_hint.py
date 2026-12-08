from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session, lazyload

from ..config import settings
from ..database import get_db
from ..models import AIInteraction, GameSession, GameTask, Learner, Province
from ..schemas import AIRequest, AIResponse, AISource
from ..services.rag_service import ask_ai

router = APIRouter(prefix="/ai", tags=["Yapay Zekâ"])

# Tek süreç içinde çalışan hafif bir pencere. Dağıtık kurulumda ters proxy
# katmanında ek hız sınırı uygulanması önerilir; oyun akışını kilitlemez.
_rate_lock = threading.Lock()
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)
_RATE_WINDOW_SECONDS = 60.0


def _enforce_rate_limit(key: str) -> None:
    now = time.monotonic()
    with _rate_lock:
        bucket = _rate_buckets[key]
        while bucket and now - bucket[0] >= _RATE_WINDOW_SECONDS:
            bucket.popleft()
        if len(bucket) >= settings.ai_rate_limit_per_minute:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    "Rehber Anka'ya çok hızlı soru sordun. Bir dakika içinde yeniden "
                    "deneyebilirsin."
                ),
            )
        bucket.append(now)


def _get_session(db: Session, session_id: str) -> GameSession:
    session = db.get(GameSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Oyun oturumu bulunamadı.")
    return session


def _get_learner(db: Session, learner_id: str) -> Learner:
    learner = db.get(Learner, learner_id)
    if learner is None:
        raise HTTPException(status_code=404, detail="Öğrenci profili bulunamadı.")
    return learner


@router.post(
    "/sessions/{session_id}/hint",
    response_model=AIResponse,
    summary="Güvenli RAG ipucu ve açıklama iste",
)
def request_hint(
    session_id: str,
    payload: AIRequest,
    db: Session = Depends(get_db),
) -> AIResponse:
    session = _get_session(db, session_id)
    learner = _get_learner(db, session.learner_id)
    if not session.is_active:
        raise HTTPException(
            status_code=409,
            detail="Bu oturum kapatılmış. Yeni bir oyun turu başlat.",
        )

    task = db.scalar(
        select(GameTask)
        .where(GameTask.id == payload.task_id)
        .options(lazyload(GameTask.target_province))
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Görev bulunamadı.")
    if task.session_id != session.id:
        raise HTTPException(status_code=403, detail="Görev bu oturuma ait değil.")

    selected: Province | None = None
    if payload.selected_plate is not None:
        selected = db.scalar(
            select(Province).where(Province.plate_code == payload.selected_plate)
        )
        if selected is None:
            raise HTTPException(status_code=404, detail="Seçilen il bulunamadı.")

    _enforce_rate_limit(learner.id)

    result = ask_ai(
        db,
        learner=learner,
        task=task,
        intent=payload.intent,
        question=payload.question,
        selected=selected,
    )

    # İpucu sayacı yalnızca gerçekten yardım üretilen ve görev henüz
    # tamamlanmamış isteklerde artar. Atomik UPDATE ile çift sayım önlenir.
    if result.hint_used and not task.is_correct:
        db.execute(
            update(GameTask)
            .where(GameTask.id == task.id)
            .values(hints_used=GameTask.hints_used + 1)
        )
        db.execute(
            update(GameSession)
            .where(GameSession.id == session.id)
            .values(hints_used=GameSession.hints_used + 1)
        )

    interaction = AIInteraction(
        learner_id=learner.id,
        session_id=session.id,
        task_id=task.id,
        intent=payload.intent,
        question=payload.question,
        response=result.answer,
        provider=result.provider,
        model=result.model,
        latency_ms=result.latency_ms,
        safety_triggered=result.safety_triggered,
    )
    db.add(interaction)
    db.commit()

    return AIResponse(
        answer=result.answer,
        provider=result.provider,
        model=result.model,
        safe=result.safe,
        target_revealed=result.target_revealed,
        sources=[AISource(**source) for source in result.sources],
        followups=result.followups,
        hint_used=result.hint_used,
        latency_ms=result.latency_ms,
    )
