from __future__ import annotations

import hashlib
import random
from collections import defaultdict
from dataclasses import dataclass, field
from .knowledge_tracing import get_province_mastery, P_INITIAL
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..constants import (
    CATEGORY_LABELS,
    DIFFICULTY_DESCRIPTIONS,
    DIFFICULTY_LABELS,
    REGION_LABELS,
)
from ..models import (
    Attempt,
    ConfusionPair,
    GameSession,
    GameTask,
    Learner,
    LearnerPerformance,
    Province,
)
from .game_rules import (
    build_city_finder_prompt,
    build_clue_chips,
    build_drag_drop_prompt,
)

CATEGORIES = tuple(CATEGORY_LABELS.keys())
MODES = ("city_finder", "drag_drop")


@dataclass
class AdaptationDecision:
    target: Province
    mode: str
    category: str
    difficulty: int
    focus_region: str
    adaptation_note: str
    clue_chips: list[str] = field(default_factory=list)

    @property
    def prompt(self) -> str:
        if self.mode == "drag_drop":
            return build_drag_drop_prompt(self.target, self.difficulty)
        return build_city_finder_prompt(self.target, self.category, self.difficulty)


def _rng(seed_basis: str) -> random.Random:
    digest = hashlib.sha256(seed_basis.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def initial_difficulty(learner: Learner) -> int:
    if learner.knowledge_level == 4:
        return 3
    elif learner.knowledge_level >=2:
        return 2
    return 1


def recommended_difficulty(db: Session, learner: Learner, fallback: int) -> int:
    attempts = db.scalars(
        select(Attempt)
        .where(Attempt.learner_id == learner.id)
        .order_by(Attempt.created_at.desc())
        .limit(12)
    ).all()
    if len(attempts) < 6:
        return max(1, min(3, fallback or initial_difficulty(learner)))
    accuracy = sum(1 for attempt in attempts if attempt.is_correct) / len(attempts)
    current = attempts[0].difficulty
    if len(attempts) >= 10 and accuracy >= 0.82 and current < 3:
        return 3
    if accuracy >= 0.64 and current < 2:
        return 2
    if accuracy < 0.42 and current > 1:
        return current - 1
    if accuracy >= 0.78 and current == 2:
        return 3
    if accuracy < 0.5 and current == 3:
        return 2
    return max(1, min(3, current))


def _region_stats(
    db: Session, learner: Learner
) -> tuple[dict[str, set[int]], dict[str, int], dict[str, int], dict[str, int]]:
    provinces = db.scalars(select(Province)).all()
    totals: dict[str, int] = defaultdict(int)
    for province in provinces:
        totals[province.region] += 1

    attempts = db.scalars(
        select(Attempt).where(Attempt.learner_id == learner.id)
    ).all()
    province_by_id = {province.id: province for province in provinces}
    discovered: dict[str, set[int]] = defaultdict(set)
    attempts_by_region: dict[str, int] = defaultdict(int)
    correct_by_region: dict[str, int] = defaultdict(int)
    for attempt in attempts:
        province = province_by_id.get(attempt.target_province_id)
        if province is None:
            continue
        attempts_by_region[province.region] += 1
        if attempt.is_correct:
            discovered[province.region].add(province.id)
            correct_by_region[province.region] += 1
    return dict(discovered), dict(totals), dict(attempts_by_region), dict(correct_by_region)


def choose_focus_region(db: Session, learner: Learner) -> str:
    discovered, totals, attempts, correct = _region_stats(db, learner)
    region_order = list(REGION_LABELS.keys())
    best_region = region_order[0]
    best_score = -1.0
    seen_any = False
    for region in region_order:
        total = totals.get(region, 1)
        completion = len(discovered.get(region, set())) / total
        region_attempts = attempts.get(region, 0)
        accuracy = correct.get(region, 0) / region_attempts if region_attempts else 0.0
        if region_attempts:
            seen_any = True
        score = (1 - completion) * 2.0 + (1 - accuracy) * 0.8
        if region_attempts == 0:
            score += 0.35
        if score > best_score:
            best_score = score
            best_region = region
    return best_region


def _category_stats(db: Session, learner: Learner) -> dict[str, tuple[int, int]]:
    rows = db.execute(
        select(LearnerPerformance.category, LearnerPerformance.attempts, LearnerPerformance.correct)
        .where(LearnerPerformance.learner_id == learner.id)
    ).all()
    stats: dict[str, list[int]] = {category: [0, 0] for category in CATEGORIES}
    for category, attempts, correct in rows:
        if category in stats:
            stats[category][0] += attempts
            stats[category][1] += correct
    return {key: (values[0], values[1]) for key, values in stats.items()}


def choose_category(
    db: Session,
    learner: Learner,
    session: GameSession,
    rng: random.Random,
) -> str:
    if session.preferred_category in CATEGORIES:
        return str(session.preferred_category)
    stats = _category_stats(db, learner)
    weights: list[float] = []
    for category in CATEGORIES:
        attempts, correct = stats[category]
        if attempts == 0:
            weight = 1.8
        else:
            accuracy = correct / attempts
            weight = 1.0 + (1 - accuracy) * 3.0 + (1 / (attempts + 1)) * 0.65
        if category == "yon_bolge_komsular" and attempts == 0:
            weight += 0.3
        weights.append(weight)
    return rng.choices(list(CATEGORIES), weights=weights, k=1)[0]


def choose_mode(
    db: Session,
    learner: Learner,
    session: GameSession,
    rng: random.Random,
) -> str:
    if session.preferred_mode in MODES:
        return str(session.preferred_mode)
    rows = db.execute(
        select(
            LearnerPerformance.mode,
            LearnerPerformance.attempts,
            LearnerPerformance.correct,
        ).where(LearnerPerformance.learner_id == learner.id)
    ).all()
    stats: dict[str, list[int]] = {mode: [0, 0] for mode in MODES}
    for mode, attempts, correct in rows:
        if mode in stats:
            stats[mode][0] += attempts
            stats[mode][1] += correct

    last_attempt = db.scalar(
        select(Attempt)
        .where(Attempt.learner_id == learner.id)
        .order_by(Attempt.created_at.desc())
        .limit(1)
    )
    weights: list[float] = []
    for mode in MODES:
        attempts, correct = stats[mode]
        if attempts == 0:
            weight = 1.3
        else:
            accuracy = correct / attempts
            weight = 1.0 + (1 - accuracy) * 2.0
        if last_attempt is not None and last_attempt.mode == mode:
            weight *= 0.55
        weights.append(weight)
    return rng.choices(list(MODES), weights=weights, k=1)[0]


def _recent_target_ids(db: Session, session: GameSession, limit: int = 4) -> set[int]:
    rows = db.execute(
        select(GameTask.target_province_id)
        .where(GameTask.session_id == session.id)
        .order_by(GameTask.created_at.desc())
        .limit(limit)
    ).all()
    return {row[0] for row in rows}


def _candidate_score(
    province: Province,
    stats: tuple[int, int],
    category_stats: tuple[int, int],
    confusion_targets: dict[int, int],
    confused_neighbours: set[int],
    focus_region: str,
    difficulty: int,
    mastery: float = P_INITIAL,
) -> float:
    attempts, correct = stats
    score = 1.0
    # bkt tabanli ogrenme ihtiyaci
    score += (1.0 - mastery) * 3.0
    if attempts == 0:
        score += 1.75
    else:
        accuracy = correct / attempts
        score += (1.0 - accuracy) * 3.2
        if accuracy < 0.5:
            score += 1.15
        if attempts < 2:
            score += 0.55
    if category_stats[0] == 0:
        score += 0.75
    else:
        category_accuracy = category_stats[1] / category_stats[0]
        score += (1.0 - category_accuracy) * 1.1
    score += min(2.4, confusion_targets.get(province.id, 0) * 0.9)
    if province.id in confused_neighbours:
        score += 0.8
    if difficulty == 1:
        score += 0.9 if province.region == focus_region else -100.0
    elif difficulty == 2:
        score += 0.35 if province.region == focus_region else 0.0
    return max(0.01, score)


def select_target(
    db: Session,
    learner: Learner,
    session: GameSession,
    category: str,
    difficulty: int,
    focus_region: str,
    rng: random.Random,
    exclude_target_ids: set[int] | None = None,
) -> Province:
    provinces = db.scalars(
        select(Province).options(selectinload(Province.neighbours))
    ).all()
    if not provinces:
        raise RuntimeError("İl verisi yüklenmemiş.")

    recent_correct_ids = {
        attempt.target_province_id
        for attempt in db.scalars(
            select(Attempt)
            .where(
                Attempt.learner_id == learner.id,
                Attempt.is_correct.is_(True),
            )
            .order_by(Attempt.created_at.desc())
            .limit(3)
        ).all()
    }
    exclude = set(exclude_target_ids or set()) | _recent_target_ids(db, session, 4)

    performance = db.scalars(
        select(LearnerPerformance).where(LearnerPerformance.learner_id == learner.id)
    ).all()
    stats_by_province: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    stats_by_province_category: dict[tuple[int, str], list[int]] = defaultdict(lambda: [0, 0])
    for metric in performance:
        stats_by_province[metric.province_id][0] += metric.attempts
        stats_by_province[metric.province_id][1] += metric.correct
        key = (metric.province_id, metric.category)
        stats_by_province_category[key][0] += metric.attempts
        stats_by_province_category[key][1] += metric.correct

    confusions = db.scalars(
        select(ConfusionPair)
        .where(ConfusionPair.learner_id == learner.id)
        .order_by(ConfusionPair.count.desc())
        .limit(20)
    ).all()
    confusion_targets: dict[int, int] = defaultdict(int)
    confused_neighbours: set[int] = set()
    province_by_id = {province.id: province for province in provinces}
    for pair in confusions:
        confusion_targets[pair.target_province_id] += pair.count
        target_province = province_by_id.get(pair.target_province_id)
        if target_province:
            confused_neighbours.update(neighbour.id for neighbour in target_province.neighbours)

    mastery_by_province = get_province_mastery(
        db, learner.id
    )
    candidates = provinces
    if difficulty == 1:
        regional = [province for province in provinces if province.region == focus_region]
        if regional:
            candidates = regional

    def scored(pool: list[Province]) -> list[tuple[Province, float]]:
        return [
            (
                province,
                _candidate_score(
                    province,
                    (stats_by_province[province.id][0], stats_by_province[province.id][1]),
                    (
                        stats_by_province_category[(province.id, category)][0],
                        stats_by_province_category[(province.id, category)][1],
                    ),
                    confusion_targets,
                    confused_neighbours,
                    focus_region,
                    difficulty,
                    mastery=mastery_by_province.get(
                        province.id, P_INITIAL
                    ),
                ),
            )
            for province in pool
        ]

    ranked_all = scored(candidates)
    ranked = [(p, s) for p, s in ranked_all if p.id not in exclude and p.id not in recent_correct_ids]
    if not ranked:
        ranked = [(p, s) for p, s in ranked_all if p.id not in (exclude_target_ids or set())]
    if not ranked:
        ranked = ranked_all
    if len(ranked) > 1 and {p.id for p, _ in ranked}.issubset(recent_correct_ids):
        ranked = [(p, s) for p, s in ranked_all if p.id not in (exclude_target_ids or set())] or ranked_all
    ranked.sort(key=lambda pair: (pair[1], pair[0].plate_code), reverse=True)
    # en zayıf 12 aday arasindan secim yap
    shortlist = ranked[: min(12, len(ranked))]
    weights = [item[1] for item in shortlist]
    return rng.choices([item[0] for item in shortlist], weights=weights, k=1)[0]


def build_decision(
    db: Session,
    learner: Learner,
    session: GameSession,
    *,
    mode_override: str | None = None,
    category_override: str | None = None,
    exclude_target_ids: set[int] | None = None,
    salt: str = "",
) -> AdaptationDecision:
    rng = _rng(f"{session.id}:{session.attempts}:{salt}")
    difficulty = max(1, min(3, session.difficulty))
    focus_region = choose_focus_region(db, learner)
    category = category_override if category_override in CATEGORIES else choose_category(
        db, learner, session, rng
    )
    mode = mode_override if mode_override in MODES else choose_mode(db, learner, session, rng)
    target = select_target(
        db,
        learner,
        session,
        category,
        difficulty,
        focus_region,
        rng,
        exclude_target_ids=exclude_target_ids,
    )
    note_parts = [
        f"{CATEGORY_LABELS[category]} becerini çalıştırıyorsun.",
        f"{DIFFICULTY_LABELS[difficulty]} düzeyi: {DIFFICULTY_DESCRIPTIONS[difficulty]}",
    ]
    if difficulty == 1:
        note_parts.append(
            f"Bu turda {REGION_LABELS[focus_region]} Bölgesi'ne odaklanıyoruz."
        )
    elif difficulty == 2:
        note_parts.append("Komşuluk ve yön ilişkileri seni doğru konuma götürecek.")
    else:
        note_parts.append("Dilsiz haritada tüm Türkiye'yi okuyorsun.")
    if any(pair.count >= 2 for pair in db.scalars(
        select(ConfusionPair).where(
            ConfusionPair.learner_id == learner.id,
            ConfusionPair.count >= 2,
        ).limit(1)
    ).all()):
        note_parts.append("Daha önce karıştırdığın konumlara özel bir tekrar ekledim.")
    return AdaptationDecision(
        target=target,
        mode=mode,
        category=category,
        difficulty=difficulty,
        focus_region=focus_region,
        adaptation_note=" ".join(note_parts),
        clue_chips=build_clue_chips(target, category, difficulty, mode),
    )


def adaptation_summary(db: Session, learner: Learner) -> dict:
    last_attempt = db.scalar(
        select(Attempt)
        .where(Attempt.learner_id == learner.id)
        .order_by(Attempt.created_at.desc())
        .limit(1)
    )
    focus_region = choose_focus_region(db, learner)
    stats = _category_stats(db, learner)
    if last_attempt is not None:
        difficulty = recommended_difficulty(db, learner, last_attempt.difficulty)
    else:
        difficulty = initial_difficulty(learner)

    # en zayif kategoride daha cok calisma oner
    category_scores: list[tuple[str, float]] = []
    for category, (attempts, correct) in stats.items():
        if attempts == 0:
            score = 1.1
        else:
            score = 1.0 - correct / attempts + 0.15
        category_scores.append((category, score))
    category = max(category_scores, key=lambda item: item[1])[0]
    if last_attempt is not None and last_attempt.category in CATEGORY_LABELS:
        # oneri cesitliligi
        if category == last_attempt.category and stats[category][0] >= 2:
            alternative = sorted(category_scores, key=lambda item: item[1], reverse=True)
            category = next((item[0] for item in alternative if item[0] != category), category)

    message = (
        f"{REGION_LABELS[focus_region]} Bölgesi'ndeki keşif oranını artırmak ve "
        f"{CATEGORY_LABELS[category]} becerini güçlendirmek için görevler hazırladım."
    )
    next_tip = {
        1: "Bölge rengini ve komşu sınırları incele; ipucu panelinden somut bir çıkarım iste.",
        2: "Önce komşulukları, sonra yön oklarını kontrol et. Yanlış cevapta mesafeyi de kullan.",
        3: "Dilsiz haritada kıyı, yükselti ve komşulukları birlikte değerlendir.",
    }[difficulty]
    return {
        "difficulty": difficulty,
        "difficulty_label": DIFFICULTY_LABELS[difficulty],
        "focus_region": focus_region,
        "focus_region_label": REGION_LABELS[focus_region],
        "focus_category": category,
        "focus_category_label": CATEGORY_LABELS[category],
        "message": message,
        "next_step_tip": next_tip,
    }
