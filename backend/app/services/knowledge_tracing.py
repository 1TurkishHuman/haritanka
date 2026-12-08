from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..models import Attempt

# baslangic bkt parametreleri
P_INITIAL = 0.30
P_LEARN = 0.15
P_GUESS = 0.20
P_SLIP = 0.10


def update_mastery(
    mastery: float,
    is_correct: bool,
    hints_used: int = 0
) -> float:

    guess = P_GUESS
    slip = P_SLIP

    if hints_used > 0:
        guess = 0.50

    if is_correct:
        posterior = (
            mastery * (1 - slip)
        ) / (
            mastery * (1 - slip)
            + (1 - mastery) * guess
        )
    else:
        posterior = (
            mastery * slip
        ) / (
            mastery * slip
            + (1 - mastery) * (1 - guess)
        )


    updated = posterior + (1 - posterior) * P_LEARN

    return max(0.01, min(0.99, updated))

def get_province_mastery(
    db: Session,
    learner_id: str
) -> dict[int, float]:

    attempts = db.scalars(
        select(Attempt)
        .where(Attempt.learner_id == learner_id)
        .order_by(Attempt.created_at, Attempt.id)
    ).all()

    mastery_by_province = {}
    seen_tasks = set()

    for attempt in attempts:

        if attempt.task_id in seen_tasks:
            continue

        seen_tasks.add(attempt.task_id)

        province_id = attempt.target_province_id

        current_mastery = mastery_by_province.get(
            province_id,
            P_INITIAL
        )

        mastery_by_province[province_id] = update_mastery(
            mastery=current_mastery,
            is_correct=attempt.is_correct,
            hints_used=attempt.hints_used
        )

    return mastery_by_province