from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..constants import (
    CATEGORY_LABELS,
    DIFFICULTY_LABELS,
    MODE_LABELS,
    REGION_COLORS,
    REGION_LABELS,
)
from ..models import (
    Attempt,
    Badge,
    ConfusionPair,
    GameSession,
    GameTask,
    Learner,
    LearnerBadge,
    LearnerPerformance,
    Province,
)
from ..schemas import (
    AttemptOut,
    BadgeOut,
    ConfusionOut,
    LearnerOut,
    ProvinceOption,
    SessionSummary,
)
from .game_rules import classify_accuracy, evaluate_answer


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def level_info(total_xp: int) -> dict[str, int | str]:
    step = max(50, settings.level_xp_step)
    total_xp = max(0, int(total_xp or 0))
    level = 1 + total_xp // step
    remainder = total_xp % step
    if level <= 2:
        title = "Yeni Kâşif"
    elif level <= 4:
        title = "Yol Bulucu"
    elif level <= 7:
        title = "Harita Ustası"
    else:
        title = "Coğrafya Yıldızı"
    return {
        "level": level,
        "title": title,
        "progress_percent": int(round(remainder / step * 100)),
        "xp_in_level": remainder,
        "xp_for_next": step,
        "total_xp": total_xp,
    }


def learner_out(learner: Learner) -> LearnerOut:
    info = level_info(learner.total_xp)
    return LearnerOut(
        id=learner.id,
        display_name=learner.display_name,
        knowledge_level=learner.knowledge_level,
        avatar=learner.avatar,
        total_xp=learner.total_xp,
        current_streak=learner.current_streak,
        longest_streak=learner.longest_streak,
        level=int(info["level"]),
        level_progress=int(info["progress_percent"]),
        xp_to_next_level=int(info["xp_for_next"] - info["xp_in_level"]),
        created_at=learner.created_at,
    )


def session_summary(session: GameSession, learner: Learner) -> SessionSummary:
    info = level_info(learner.total_xp)
    accuracy = int(round(session.correct / session.attempts * 100)) if session.attempts else 0
    return SessionSummary(
        id=session.id,
        learner_id=session.learner_id,
        preferred_mode=session.preferred_mode,
        preferred_category=session.preferred_category,
        difficulty=session.difficulty,
        difficulty_label=DIFFICULTY_LABELS.get(session.difficulty, str(session.difficulty)),
        session_xp=session.session_xp,
        total_xp=learner.total_xp,
        level=int(info["level"]),
        level_progress=int(info["progress_percent"]),
        xp_to_next_level=max(0, int(info["xp_for_next"] - info["xp_in_level"])),
        streak=session.streak,
        max_streak=session.max_streak,
        attempts=session.attempts,
        correct=session.correct,
        accuracy=accuracy,
        hints_used=session.hints_used,
        is_active=session.is_active,
    )


def _region_completion(db: Session, learner_id: str) -> dict[str, set[str]]:
    rows = db.execute(
        select(Province.region, Province.name)
        .join(Attempt, Attempt.target_province_id == Province.id)
        .where(Attempt.learner_id == learner_id, Attempt.is_correct.is_(True))
        .distinct()
    ).all()
    result: dict[str, set[str]] = {}
    for region, name in rows:
        result.setdefault(region, set()).add(name)
    return result


def award_badges(db: Session, learner: Learner, session: GameSession) -> list[BadgeOut]:
    """Kazanılan rozetleri idempotent biçimde hesaplar ve kaydeder."""
    badges = db.scalars(select(Badge).order_by(Badge.sort_order, Badge.id)).all()
    if not badges:
        return []
    existing_ids = {
        row.badge_id
        for row in db.scalars(
            select(LearnerBadge).where(LearnerBadge.learner_id == learner.id)
        ).all()
    }
    total_correct = int(
        db.scalar(
            select(func.count(Attempt.id)).where(
                Attempt.learner_id == learner.id, Attempt.is_correct.is_(True)
            )
        )
        or 0
    )
    no_hint_correct = int(
        db.scalar(
            select(func.count(Attempt.id)).where(
                Attempt.learner_id == learner.id,
                Attempt.is_correct.is_(True),
                Attempt.hints_used == 0,
            )
        )
        or 0
    )
    region_completion = _region_completion(db, learner.id)
    one_region_complete = any(
        len(names) >= len([p for p in db.scalars(select(Province).where(Province.region == region))])
        for region, names in region_completion.items()
    )
    all_regions = len(region_completion) >= len(REGION_LABELS)

    earned_codes: set[str] = set()
    if total_correct >= 1:
        earned_codes.add("first_correct")
    if total_correct >= 10:
        earned_codes.add("correct_10")
    if total_correct >= 25:
        earned_codes.add("correct_25")
    if total_correct >= 50:
        earned_codes.add("correct_50")
    if session.max_streak >= 3 or learner.current_streak >= 3:
        earned_codes.add("streak_3")
    if session.max_streak >= 5 or learner.current_streak >= 5:
        earned_codes.add("streak_5")
    if one_region_complete:
        earned_codes.add("region_complete")
    if session.difficulty >= 3:
        earned_codes.add("difficulty_3")
    if no_hint_correct >= 5:
        earned_codes.add("no_hint_5")
    if all_regions:
        earned_codes.add("explorer_all_regions")

    new_badges: list[BadgeOut] = []
    for badge in badges:
        if badge.code not in earned_codes or badge.id in existing_ids:
            continue
        db.add(LearnerBadge(learner_id=learner.id, badge_id=badge.id))
        new_badges.append(
            BadgeOut(
                code=badge.code,
                title=badge.title,
                description=badge.description,
                icon=badge.icon,
                color=badge.color,
                earned=True,
                earned_at=now_utc(),
            )
        )
    db.flush()
    return new_badges


def record_attempt(
    db: Session,
    *,
    session: GameSession,
    learner: Learner,
    task: GameTask,
    selected: Province,
    response_ms: int,
    points: int,
    first_correct: bool,
) -> tuple[Attempt, list[BadgeOut]]:
    #her hamleyi kaydet ve guncelle
    target = task.target_province
    evaluation = evaluate_answer(target, selected, task.difficulty)
    is_correct = evaluation.is_correct
    hints_used = task.hints_used
    attempt = Attempt(
        learner_id=learner.id,
        session_id=session.id,
        task_id=task.id,
        target_province_id=target.id,
        selected_province_id=selected.id,
        mode=task.mode,
        category=task.category,
        difficulty=task.difficulty,
        is_correct=is_correct,
        response_ms=max(0, min(response_ms, 600_000)),
        hints_used=hints_used,
        distance_km=evaluation.distance_km,
        direction=evaluation.direction,
    )
    db.add(attempt)

    metric = db.scalar(
        select(LearnerPerformance).where(
            LearnerPerformance.learner_id == learner.id,
            LearnerPerformance.province_id == target.id,
            LearnerPerformance.category == task.category,
            LearnerPerformance.mode == task.mode,
        )
    )
    if metric is None:
        metric = LearnerPerformance(
            learner_id=learner.id,
            province_id=target.id,
            category=task.category,
            mode=task.mode,
            attempts=0,
            correct=0,
            response_ms_total=0,
            hints_total=0,
        )
        db.add(metric)
    metric.attempts += 1
    metric.response_ms_total += attempt.response_ms
    metric.hints_total += hints_used
    if is_correct:
        metric.correct += 1
    metric.last_seen_at = now_utc()

    if not is_correct:
        confusion = db.scalar(
            select(ConfusionPair).where(
                ConfusionPair.learner_id == learner.id,
                ConfusionPair.target_province_id == target.id,
                ConfusionPair.selected_province_id == selected.id,
            )
        )
        if confusion is None:
            confusion = ConfusionPair(
                learner_id=learner.id,
                target_province_id=target.id,
                selected_province_id=selected.id,
                count=1,
            )
            db.add(confusion)
        else:
            confusion.count += 1
            confusion.last_seen_at = now_utc()

    session.attempts += 1
    if is_correct:
        session.correct += 1
        session.streak += 1
        session.max_streak = max(session.max_streak, session.streak)
        learner.current_streak += 1
        learner.longest_streak = max(learner.longest_streak, learner.current_streak)
        if first_correct and points > 0:
            session.session_xp += points
            learner.total_xp += points
    else:
        session.streak = 0
        learner.current_streak = 0

    learner.last_practice_at = now_utc()
    task.attempts += 1
    if task.answered_at is None:
        task.answered_at = now_utc()
    if is_correct:
        task.is_correct = True

    db.flush()
    new_badges = award_badges(db, learner, session)
    return attempt, new_badges


def _province_option(province: Province) -> ProvinceOption:
    return ProvinceOption(
        plate_code=province.plate_code,
        name=province.name,
        region=province.region,
        region_label=REGION_LABELS.get(province.region, province.region),
        elevation_m=province.elevation_m,
    )


def build_dashboard(db: Session, learner: Learner) -> dict:
    from .adaptation_engine import adaptation_summary

    attempts = db.scalars(
        select(Attempt)
        .where(Attempt.learner_id == learner.id)
        .order_by(Attempt.created_at.desc())
    ).all()
    total_attempts = len(attempts)
    correct_attempts = sum(1 for attempt in attempts if attempt.is_correct)
    accuracy = round(correct_attempts / total_attempts * 100) if total_attempts else 0
    total_response_seconds = sum(attempt.response_ms for attempt in attempts) / 1000.0
    average_response_seconds = (
        total_response_seconds / total_attempts if total_attempts else 0.0
    )
    hints_used = int(
        db.scalar(
            select(func.sum(GameSession.hints_used)).where(
                GameSession.learner_id == learner.id
            )
        )
        or 0
    )

    discovered = {
        attempt.target_province_id for attempt in attempts if attempt.is_correct
    }
    all_provinces = db.scalars(select(Province)).all()
    province_by_id = {province.id: province for province in all_provinces}
    total_by_region: dict[str, int] = {}
    for province in all_provinces:
        total_by_region[province.region] = total_by_region.get(province.region, 0) + 1

    region_correct: dict[str, set[int]] = {}
    region_attempts: dict[str, int] = {}
    region_correct_count: dict[str, int] = {}
    category_attempts: dict[str, int] = {}
    category_correct: dict[str, int] = {}
    province_stats: dict[int, dict[str, int | float]] = {}
    for attempt in attempts:
        target = province_by_id.get(attempt.target_province_id)
        if target is None:
            continue
        region_attempts[target.region] = region_attempts.get(target.region, 0) + 1
        category_attempts[attempt.category] = category_attempts.get(attempt.category, 0) + 1
        if attempt.is_correct:
            region_correct.setdefault(target.region, set()).add(target.id)
            region_correct_count[target.region] = region_correct_count.get(target.region, 0) + 1
            category_correct[attempt.category] = category_correct.get(attempt.category, 0) + 1
        stats = province_stats.setdefault(
            target.id,
            {"attempts": 0, "correct": 0, "response_ms": 0, "name": target.name},
        )
        stats["attempts"] = int(stats["attempts"]) + 1
        stats["correct"] = int(stats["correct"]) + (1 if attempt.is_correct else 0)
        stats["response_ms"] = int(stats["response_ms"]) + attempt.response_ms

    regions = []
    for key, label in REGION_LABELS.items():
        total = total_by_region.get(key, 0)
        completed = len(region_correct.get(key, set()))
        attempts_in_region = region_attempts.get(key, 0)
        regions.append(
            {
                "key": key,
                "name": label,
                "color": REGION_COLORS[key],
                "completed": completed,
                "total": total,
                "percent": int(round(completed / total * 100)) if total else 0,
                "attempts": attempts_in_region,
                "accuracy": (
                    int(round(region_correct_count.get(key, 0) / attempts_in_region * 100))
                    if attempts_in_region
                    else 0
                ),
            }
        )

    categories = []
    for key, label in CATEGORY_LABELS.items():
        cat_attempts = category_attempts.get(key, 0)
        cat_correct = category_correct.get(key, 0)
        cat_accuracy = cat_correct / cat_attempts if cat_attempts else 0.0
        categories.append(
            {
                "key": key,
                "label": label,
                "attempts": cat_attempts,
                "correct": cat_correct,
                "accuracy": int(round(cat_accuracy * 100)),
                "strength": classify_accuracy(cat_accuracy) if cat_attempts else "Keşfediliyor",
            }
        )

    difficult: list[dict] = []
    for province_id, stats in province_stats.items():
        count = int(stats["attempts"])
        correct = int(stats["correct"])
        if count == 0 or correct >= count:
            continue
        province = province_by_id[province_id]
        difficult.append(
            {
                "plate_code": province.plate_code,
                "name": province.name,
                "region": province.region,
                "region_label": REGION_LABELS.get(province.region, province.region),
                "attempts": count,
                "correct": correct,
                "accuracy": int(round(correct / count * 100)),
                "avg_response_seconds": round(int(stats["response_ms"]) / count / 1000.0, 1),
                "_weakness": (1 - correct / count) * (1 + min(count, 4) * 0.08),
            }
        )
    difficult.sort(key=lambda item: (-item["_weakness"], -item["attempts"], item["name"]))
    difficult = difficult[:5]
    for item in difficult:
        item.pop("_weakness", None)

    from sqlalchemy.orm import aliased

    target_alias = aliased(Province)
    selected_alias = aliased(Province)
    confusion_rows = db.execute(
        select(ConfusionPair, target_alias, selected_alias)
        .join(target_alias, ConfusionPair.target_province_id == target_alias.id)
        .join(selected_alias, ConfusionPair.selected_province_id == selected_alias.id)
        .where(ConfusionPair.learner_id == learner.id)
        .order_by(ConfusionPair.count.desc(), ConfusionPair.last_seen_at.desc())
        .limit(5)
    ).all()
    confusion_output = [
        ConfusionOut(
            target=_province_option(target),
            selected=_province_option(selected),
            count=pair.count,
        )
        for pair, target, selected in confusion_rows
    ]

    badges = db.scalars(select(Badge).order_by(Badge.sort_order, Badge.id)).all()
    earned = {
        row.badge_id: row.earned_at
        for row in db.scalars(
            select(LearnerBadge).where(LearnerBadge.learner_id == learner.id)
        ).all()
    }
    badge_output = [
        BadgeOut(
            code=badge.code,
            title=badge.title,
            description=badge.description,
            icon=badge.icon,
            color=badge.color,
            earned=badge.id in earned,
            earned_at=earned.get(badge.id),
        )
        for badge in badges
    ]

    recent_attempts = []
    for attempt in attempts[:8]:
        target = province_by_id.get(attempt.target_province_id)
        selected = province_by_id.get(attempt.selected_province_id or -1)
        if target is None:
            continue
        recent_attempts.append(
            AttemptOut(
                id=attempt.id,
                target=_province_option(target),
                selected=_province_option(selected) if selected else None,
                mode=attempt.mode,
                category=attempt.category,
                is_correct=attempt.is_correct,
                response_seconds=round(attempt.response_ms / 1000.0, 1),
                created_at=attempt.created_at,
            )
        )

    adaptation = adaptation_summary(db, learner)
    sessions_completed = int(
        db.scalar(
            select(func.count(GameSession.id)).where(
                GameSession.learner_id == learner.id,
                GameSession.ended_at.is_not(None),
            )
        )
        or 0
    )
    info = level_info(learner.total_xp)
    return {
        "learner": learner_out(learner),
        "level": info,
        "overview": {
            "attempts": total_attempts,
            "correct": correct_attempts,
            "accuracy": accuracy,
            "total_response_seconds": round(total_response_seconds, 1),
            "average_response_seconds": round(average_response_seconds, 1),
            "hints_used": hints_used,
            "provinces_discovered": len(discovered),
            "provinces_total": len(all_provinces),
            "sessions_completed": sessions_completed,
        },
        "regions": regions,
        "categories": categories,
        "difficult_provinces": difficult,
        "confusions": confusion_output,
        "badges": badge_output,
        "recent_attempts": recent_attempts,
        "adaptation": adaptation,
        "recommended_mode": "city_finder" if len(attempts) % 2 == 0 else "drag_drop",
    }
