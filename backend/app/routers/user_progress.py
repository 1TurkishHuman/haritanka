from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from ..constants import REGION_LABELS
from ..database import get_db
from ..models import Attempt, Learner, Province
from ..schemas import (
    AttemptHistoryOut,
    AttemptOut,
    CategoryKey,
    GameMode,
    LearnerCreate,
    LearnerOut,
    ProgressDashboard,
    ProvinceOption,
)
from ..services.performance_tracker import build_dashboard, learner_out

router = APIRouter(prefix="/users", tags=["Öğrenciler"])

_AVATARS = ("🧭", "🦉", "🦊", "🐼", "🚀", "🌟", "🐝", "🦁")


def _get_learner(db: Session, learner_id: str) -> Learner:
    learner = db.get(Learner, learner_id)
    if learner is None:
        raise HTTPException(status_code=404, detail="Öğrenci profili bulunamadı.")
    return learner


def _province_option(province: Province) -> ProvinceOption:
    return ProvinceOption(
        plate_code=province.plate_code,
        name=province.name,
        region=province.region,
        region_label=REGION_LABELS.get(province.region, province.region),
        elevation_m=province.elevation_m,
    )


@router.post(
    "/",
    response_model=LearnerOut,
    status_code=status.HTTP_201_CREATED,
    summary="Yeni öğrenci profili oluştur",
)
def create_learner(payload: LearnerCreate, db: Session = Depends(get_db)) -> LearnerOut:
    avatar = (payload.avatar or "").strip()
    if not avatar:
        avatar = _AVATARS[(payload.knowledge_level - 1) % len(_AVATARS)]
    learner = Learner(
        display_name=payload.display_name,
        knowledge_level=payload.knowledge_level,
        avatar=avatar[:8],
        total_xp=0,
        current_streak=0,
        longest_streak=0,
    )
    db.add(learner)
    db.commit()
    db.refresh(learner)
    return learner_out(learner)


@router.get(
    "/{learner_id}",
    response_model=LearnerOut,
    summary="Öğrenci profilini getir",
)
def get_learner(learner_id: str, db: Session = Depends(get_db)) -> LearnerOut:
    return learner_out(_get_learner(db, learner_id))


@router.get(
    "/{learner_id}/dashboard",
    response_model=ProgressDashboard,
    summary="Uyarlanmış ilerleme panosu",
)
def get_dashboard(
    learner_id: str, db: Session = Depends(get_db)
) -> ProgressDashboard:
    learner = _get_learner(db, learner_id)
    return ProgressDashboard(**build_dashboard(db, learner))


@router.get(
    "/{learner_id}/attempts",
    response_model=AttemptHistoryOut,
    summary="Son cevap denemeleri",
)
def get_attempt_history(
    learner_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    category: CategoryKey | None = Query(default=None),
    mode: GameMode | None = Query(default=None),
    db: Session = Depends(get_db),
) -> AttemptHistoryOut:
    _get_learner(db, learner_id)

    filters = [Attempt.learner_id == learner_id]
    if category is not None:
        filters.append(Attempt.category == category)
    if mode is not None:
        filters.append(Attempt.mode == mode)

    total = int(
        db.scalar(select(func.count(Attempt.id)).where(*filters)) or 0
    )

    target_alias = aliased(Province)
    selected_alias = aliased(Province)
    rows = db.execute(
        select(Attempt, target_alias, selected_alias)
        .join(target_alias, Attempt.target_province_id == target_alias.id)
        .outerjoin(selected_alias, Attempt.selected_province_id == selected_alias.id)
        .where(*filters)
        .order_by(Attempt.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    attempts = [
        AttemptOut(
            id=attempt.id,
            target=_province_option(target),
            selected=_province_option(selected) if selected is not None else None,
            mode=attempt.mode,
            category=attempt.category,
            is_correct=attempt.is_correct,
            response_seconds=round(attempt.response_ms / 1000.0, 1),
            created_at=attempt.created_at,
        )
        for attempt, target, selected in rows
    ]
    return AttemptHistoryOut(attempts=attempts, total=total)
