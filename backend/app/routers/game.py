from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, lazyload, selectinload

from ..config import settings
from ..constants import (
    CATEGORY_LABELS,
    DIFFICULTY_LABELS,
    MODE_LABELS,
    REGION_COLORS,
    REGION_LABELS,
)
from ..database import get_db
from ..models import (
    Attempt,
    GameSession,
    GameTask,
    Learner,
    Province,
)
from ..schemas import (
    AnswerRequest,
    AnswerResult,
    GameTaskOut,
    NextTaskRequest,
    ProvinceDetail,
    ProvinceOption,
    PuzzleRoundOut,
    PuzzleRoundRequest,
    RegionInfo,
    SessionCreate,
    SessionEndOut,
    SessionPreferencesUpdate,
    SessionStartOut,
    SessionSummary,
    TaskEnvelope,
)
from ..seed_data import NEIGHBOURS
from ..services.adaptation_engine import (
    adaptation_summary,
    build_decision,
    initial_difficulty,
    recommended_difficulty,
)
from ..services.game_rules import (
    build_clue_chips,
    evaluate_answer,
    xp_for_correct,
)
from ..services.performance_tracker import (
    learner_out,
    record_attempt,
    session_summary,
)

router = APIRouter(prefix="/game", tags=["Oyun"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _get_learner(db: Session, learner_id: str) -> Learner:
    learner = db.get(Learner, learner_id)
    if learner is None:
        raise HTTPException(status_code=404, detail="Öğrenci profili bulunamadı.")
    return learner


def _get_session(db: Session, session_id: str, *, lock: bool = False) -> GameSession:
    statement = select(GameSession).where(GameSession.id == session_id)
    if lock:
        statement = statement.with_for_update()
    session = db.scalar(statement)
    if session is None:
        raise HTTPException(status_code=404, detail="Oyun oturumu bulunamadı.")
    return session


def _get_task(db: Session, task_id: str) -> GameTask:
    # Yalnızca görev satırını kilitle; hedef il dış birleşimde kilitlenmeye çalışılmaz.
    task = db.scalar(
        select(GameTask)
        .where(GameTask.id == task_id)
        .options(lazyload(GameTask.target_province))
        .with_for_update(of=GameTask)
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Görev bulunamadı.")
    # Kilit alındıktan sonra hedef ili ve komşularını ayrı sorgularla yükle.
    _ = task.target_province
    _ = task.target_province.neighbours
    return task


def _province_option(province: Province) -> ProvinceOption:
    return ProvinceOption(
        plate_code=province.plate_code,
        name=province.name,
        region=province.region,
        region_label=REGION_LABELS.get(province.region, province.region),
        elevation_m=province.elevation_m,
    )


def _province_detail(province: Province) -> ProvinceDetail:
    return ProvinceDetail(
        plate_code=province.plate_code,
        name=province.name,
        region=province.region,
        region_label=REGION_LABELS.get(province.region, province.region),
        elevation_m=province.elevation_m,
        is_coastal=province.is_coastal,
        sea=province.sea,
        summary=province.summary,
        geography=province.geography,
        climate=province.climate,
        economy=province.economy,
        tourism=province.tourism,
        culture=province.culture,
        neighbours=sorted(neighbour.name for neighbour in province.neighbours),
    )


def _task_out(task: GameTask) -> GameTaskOut:
    target = task.target_province
    piece = _province_option(target) if task.mode == "drag_drop" else None
    return GameTaskOut(
        id=task.id,
        mode=task.mode,
        mode_label=MODE_LABELS.get(task.mode, task.mode),
        category=task.category,
        category_label=CATEGORY_LABELS.get(task.category, task.category),
        difficulty=task.difficulty,
        difficulty_label=DIFFICULTY_LABELS.get(task.difficulty, str(task.difficulty)),
        prompt=task.prompt,
        clue_chips=build_clue_chips(
            target, task.category, task.difficulty, task.mode
        ),
        piece=piece,
        options=[],
        focus_region=task.focus_region,
        focus_region_label=(
            REGION_LABELS.get(task.focus_region) if task.focus_region else None
        ),
        adaptation_note=task.adaptation_note,
        attempts=task.attempts,
        hints_used=task.hints_used,
        created_at=task.created_at,
    )


def _new_task(
    db: Session,
    *,
    session: GameSession,
    learner: Learner,
    decision,
) -> GameTask:
    task = GameTask(
        session_id=session.id,
        learner_id=learner.id,
        target_province_id=decision.target.id,
        mode=decision.mode,
        category=decision.category,
        difficulty=decision.difficulty,
        prompt=decision.prompt,
        options=[],
        focus_region=decision.focus_region,
        adaptation_note=decision.adaptation_note,
    )
    db.add(task)
    db.flush()
    db.refresh(task)
    return task


def _set_difficulty_from_history(db: Session, learner: Learner, session: GameSession) -> None:
    session.difficulty = recommended_difficulty(db, learner, session.difficulty)


@router.get("/meta", summary="Oyun seçenekleri ve veri bilgisi")
def game_meta(db: Session = Depends(get_db)) -> dict:
    from ..database import PGVECTOR_READY
    from ..seed_data import data_version

    provinces = db.scalars(select(Province)).all()
    return {
        "categories": [
            {"key": key, "label": label, "description": ""}
            for key, label in CATEGORY_LABELS.items()
        ],
        "modes": [
            {"key": key, "label": label, "description": ""}
            for key, label in MODE_LABELS.items()
        ],
        "regions": [
            {
                "key": key,
                "name": label,
                "color": REGION_COLORS[key],
                "province_count": len(
                    [province for province in provinces if province.region == key]
                ),
            }
            for key, label in REGION_LABELS.items()
        ],
        "difficulties": [
            {
                "level": level,
                "label": DIFFICULTY_LABELS[level],
                "description": "",
            }
            for level in (1, 2, 3)
        ],
        "knowledge_levels": [1, 2, 3, 4],
        "total_provinces": len(provinces),
        "ai_enabled": settings.llm_configured,
        "pgvector_enabled": PGVECTOR_READY,
        "data_version": data_version(),
    }


@router.get(
    "/provinces",
    response_model=list[ProvinceOption],
    summary="81 ilin kısa listesi",
)
def list_provinces(db: Session = Depends(get_db)) -> list[ProvinceOption]:
    provinces = db.scalars(select(Province).order_by(Province.plate_code)).all()
    return [_province_option(province) for province in provinces]


@router.get(
    "/provinces/{plate_code}",
    response_model=ProvinceDetail,
    summary="Bir ilin doğrulanmış coğrafya kartı",
)
def get_province(plate_code: int, db: Session = Depends(get_db)) -> ProvinceDetail:
    province = db.scalar(
        select(Province)
        .where(Province.plate_code == plate_code)
        .options(selectinload(Province.neighbours))
    )
    if province is None:
        raise HTTPException(status_code=404, detail="İl bulunamadı.")
    return _province_detail(province)


@router.get("/regions", response_model=list[RegionInfo], summary="Coğrafi bölgeler")
def list_regions(db: Session = Depends(get_db)) -> list[RegionInfo]:
    provinces = db.scalars(select(Province)).all()
    return [
        RegionInfo(
            key=key,
            name=label,
            color=REGION_COLORS[key],
            province_count=len([p for p in provinces if p.region == key]),
        )
        for key, label in REGION_LABELS.items()
    ]


@router.post(
    "/sessions",
    response_model=SessionStartOut,
    status_code=status.HTTP_201_CREATED,
    summary="Yeni oyun oturumu başlat",
)
def create_session(payload: SessionCreate, db: Session = Depends(get_db)) -> SessionStartOut:
    learner = _get_learner(db, payload.learner_id)
    last_attempt = db.scalar(
        select(Attempt)
        .where(Attempt.learner_id == learner.id)
        .order_by(Attempt.created_at.desc())
        .limit(1)
    )
    difficulty = (
        recommended_difficulty(db, learner, last_attempt.difficulty)
        if last_attempt
        else initial_difficulty(learner)
    )
    session = GameSession(
        learner_id=learner.id,
        preferred_mode=payload.preferred_mode,
        preferred_category=payload.preferred_category,
        difficulty=difficulty,
        streak=0,
        is_active=True,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    recommendation = adaptation_summary(db, learner)
    return SessionStartOut(
        session=session_summary(session, learner),
        focus_message=recommendation["message"],
    )


@router.get(
    "/sessions/{session_id}",
    response_model=SessionStartOut,
    summary="Aktif oturum bilgisi",
)
def get_session(session_id: str, db: Session = Depends(get_db)) -> SessionStartOut:
    session = _get_session(db, session_id)
    learner = _get_learner(db, session.learner_id)
    recommendation = adaptation_summary(db, learner)
    return SessionStartOut(
        session=session_summary(session, learner),
        focus_message=recommendation["message"],
    )


@router.patch(
    "/sessions/{session_id}/preferences",
    response_model=SessionSummary,
    summary="Oyun modu ve içerik odağını güncelle",
)
def update_session_preferences(
    session_id: str,
    payload: SessionPreferencesUpdate,
    db: Session = Depends(get_db),
) -> SessionSummary:
    session = _get_session(db, session_id)
    if not session.is_active:
        raise HTTPException(status_code=409, detail="Bu oturum kapatılmış.")
    if "preferred_mode" in payload.model_fields_set:
        session.preferred_mode = payload.preferred_mode
    if "preferred_category" in payload.model_fields_set:
        session.preferred_category = payload.preferred_category
    db.commit()
    db.refresh(session)
    learner = _get_learner(db, session.learner_id)
    return session_summary(session, learner)


@router.post(
    "/sessions/{session_id}/next",
    response_model=TaskEnvelope,
    summary="Uyarlanmış bir sonraki görevi getir",
)
def next_task(
    session_id: str,
    payload: NextTaskRequest | None = Body(default=None),
    db: Session = Depends(get_db),
) -> TaskEnvelope:
    session = _get_session(db, session_id)
    if not session.is_active:
        raise HTTPException(status_code=409, detail="Bu oturum kapatılmış.")
    learner = _get_learner(db, session.learner_id)
    _set_difficulty_from_history(db, learner, session)
    decision = build_decision(
        db,
        learner,
        session,
        mode_override=payload.mode if payload else None,
        category_override=payload.category if payload else None,
        salt=f"s-{session.attempts}",
    )
    task = _new_task(db, session=session, learner=learner, decision=decision)
    db.commit()
    db.refresh(session)
    db.refresh(task)
    return TaskEnvelope(task=_task_out(task), session=session_summary(session, learner))


@router.post(
    "/sessions/{session_id}/puzzle-round",
    response_model=PuzzleRoundOut,
    summary="Sürükle-bırak için çok parçalı bulmaca turu",
)
def puzzle_round(
    session_id: str,
    payload: PuzzleRoundRequest | None = None,
    db: Session = Depends(get_db),
) -> PuzzleRoundOut:
    session = _get_session(db, session_id)
    if not session.is_active:
        raise HTTPException(status_code=409, detail="Bu oturum kapatılmış.")
    learner = _get_learner(db, session.learner_id)
    settings_count = payload.count if payload else 5
    category_override = payload.category if payload else None
    _set_difficulty_from_history(db, learner, session)
    tasks: list[GameTask] = []
    exclude: set[int] = set()
    for index in range(settings_count):
        decision = build_decision(
            db,
            learner,
            session,
            mode_override="drag_drop",
            category_override=category_override,
            exclude_target_ids=exclude,
            salt=f"puzzle-{session.attempts}-{index}",
        )
        exclude.add(decision.target.id)
        tasks.append(_new_task(db, session=session, learner=learner, decision=decision))
    db.commit()
    db.refresh(session)
    return PuzzleRoundOut(
        round_token=str(uuid.uuid4()),
        tasks=[_task_out(task) for task in tasks],
        session=session_summary(session, learner),
        message="İl kartlarını haritadaki doğru sınırlara yerleştir. Takıldığında Rehber Anka'dan ipucu isteyebilirsin.",
    )


@router.post(
    "/sessions/{session_id}/answer",
    response_model=AnswerResult,
    summary="Cevabı deterministik kurallarla doğrula",
)
def answer_task(
    session_id: str,
    payload: AnswerRequest,
    db: Session = Depends(get_db),
) -> AnswerResult:
    session = _get_session(db, session_id)
    if not session.is_active:
        raise HTTPException(status_code=409, detail="Bu oturum kapatılmış.")
    learner = _get_learner(db, session.learner_id)
    task = _get_task(db, payload.task_id)
    if task.session_id != session.id:
        raise HTTPException(status_code=403, detail="Görev bu oturuma ait değil.")
    if task.is_correct:
        raise HTTPException(status_code=409, detail="Bu görev zaten tamamlandı.")

    selected = db.scalar(select(Province).where(Province.plate_code == payload.selected_plate))
    if selected is None:
        raise HTTPException(status_code=404, detail="Seçilen il bulunamadı.")
    target = task.target_province
    evaluation = evaluate_answer(target, selected, task.difficulty)
    first_correct = evaluation.is_correct
    points = (
        xp_for_correct(task.difficulty, payload.response_ms, session.streak)
        if first_correct
        else 0
    )
    attempt, new_badges = record_attempt(
        db,
        session=session,
        learner=learner,
        task=task,
        selected=selected,
        response_ms=payload.response_ms,
        points=points,
        first_correct=first_correct,
    )
    _set_difficulty_from_history(db, learner, session)
    db.commit()
    db.refresh(session)
    db.refresh(learner)

    return AnswerResult(
        is_correct=evaluation.is_correct,
        task_completed=first_correct,
        selected=_province_option(selected),
        direction=evaluation.direction,
        bearing_degrees=evaluation.bearing,
        distance_km=evaluation.distance_km,
        are_neighbours=evaluation.are_neighbours,
        same_region=evaluation.same_region,
        target_region=evaluation.target_region,
        feedback=evaluation.feedback,
        points_earned=points,
        streak=session.streak,
        session=session_summary(session, learner),
        revealed_target=_province_detail(target) if evaluation.is_correct else None,
        new_badges=new_badges,
        attempt_id=attempt.id,
    )


@router.post(
    "/sessions/{session_id}/end",
    response_model=SessionEndOut,
    summary="Oyun oturumunu kapat",
)
def end_session(session_id: str, db: Session = Depends(get_db)) -> SessionEndOut:
    session = _get_session(db, session_id)
    learner = _get_learner(db, session.learner_id)
    if session.is_active:
        session.is_active = False
        session.ended_at = _utcnow()
        db.commit()
        db.refresh(session)
    return SessionEndOut(
        session=session_summary(session, learner),
        farewell=(
            f"Bu turda {session.correct} doğru cevap ve {session.session_xp} XP topladın. "
            "Haritayı keşfetmeye devam et!"
        ),
    )
