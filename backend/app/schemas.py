from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

GameMode = Literal["city_finder", "drag_drop"]
CategoryKey = Literal["harita_kavramlari", "yon_bolge_komsular", "turizm_ve_ekonomi"]
IntentKey = Literal["hint", "question", "feedback", "explain"]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


#kullanici ve oturum


class LearnerCreate(BaseModel):
    display_name: str = Field(min_length=2, max_length=32)
    knowledge_level: int = Field(ge=1, le=4)
    avatar: str | None = Field(default=None, max_length=8)

    @field_validator("display_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Ad boş olamaz.")
        return cleaned


class LearnerOut(ORMModel):
    id: str
    display_name: str
    knowledge_level: int
    avatar: str
    total_xp: int
    current_streak: int
    longest_streak: int
    level: int
    level_progress: int
    xp_to_next_level: int
    created_at: datetime


class LevelInfo(BaseModel):
    level: int
    title: str
    progress_percent: int
    xp_in_level: int
    xp_for_next: int
    total_xp: int


class SessionCreate(BaseModel):
    learner_id: str = Field(min_length=8, max_length=64)
    preferred_mode: GameMode | None = None
    preferred_category: CategoryKey | None = None


class SessionPreferencesUpdate(BaseModel):
    preferred_mode: GameMode | None = None
    preferred_category: CategoryKey | None = None


class NextTaskRequest(BaseModel):
    mode: GameMode | None = None
    category: CategoryKey | None = None


class PuzzleRoundRequest(BaseModel):
    count: int = Field(default=5, ge=3, le=6)
    category: CategoryKey | None = None


class SessionSummary(BaseModel):
    id: str
    learner_id: str
    preferred_mode: GameMode | None = None
    preferred_category: CategoryKey | None = None
    difficulty: int
    difficulty_label: str
    session_xp: int
    total_xp: int
    level: int
    level_progress: int
    xp_to_next_level: int
    streak: int
    max_streak: int
    attempts: int
    correct: int
    accuracy: int
    hints_used: int
    is_active: bool


class SessionStartOut(BaseModel):
    session: SessionSummary
    focus_message: str


class SessionEndOut(BaseModel):
    session: SessionSummary
    farewell: str


#harita ve il


class ProvinceOption(BaseModel):
    plate_code: int
    name: str
    region: str
    region_label: str
    elevation_m: int | None = None


class ProvinceDetail(ProvinceOption):
    is_coastal: bool
    sea: str | None = None
    summary: str
    geography: str
    climate: str
    economy: str
    tourism: str
    culture: str
    neighbours: list[str] = Field(default_factory=list)


class NeighbourOut(BaseModel):
    province: ProvinceOption
    direction: str
    distance_km: int


class RegionInfo(BaseModel):
    key: str
    name: str
    color: str
    province_count: int


class CategoryInfo(BaseModel):
    key: str
    label: str
    description: str


class ModeInfo(BaseModel):
    key: str
    label: str
    description: str


class DifficultyInfo(BaseModel):
    level: int
    label: str
    description: str


class GameMeta(BaseModel):
    categories: list[CategoryInfo]
    modes: list[ModeInfo]
    regions: list[RegionInfo]
    difficulties: list[DifficultyInfo]
    knowledge_levels: list[int]
    total_provinces: int
    ai_enabled: bool
    pgvector_enabled: bool
    data_version: str


#gorevler ve cevaplar


class GameTaskOut(BaseModel):
    id: str
    mode: GameMode
    mode_label: str
    category: CategoryKey
    category_label: str
    difficulty: int
    difficulty_label: str
    prompt: str
    clue_chips: list[str] = Field(default_factory=list)
    piece: ProvinceOption | None = None
    options: list[ProvinceOption] = Field(default_factory=list)
    focus_region: str | None = None
    focus_region_label: str | None = None
    adaptation_note: str
    attempts: int = 0
    hints_used: int = 0
    created_at: datetime


class TaskEnvelope(BaseModel):
    task: GameTaskOut
    session: SessionSummary


class PuzzleRoundOut(BaseModel):
    round_token: str
    tasks: list[GameTaskOut]
    session: SessionSummary
    message: str


class AnswerRequest(BaseModel):
    task_id: str = Field(min_length=8, max_length=64)
    selected_plate: int = Field(ge=1, le=81)
    response_ms: int = Field(default=0, ge=0, le=600_000)
    hints_used: int = Field(default=0, ge=0, le=50)


class BadgeOut(BaseModel):
    code: str
    title: str
    description: str
    icon: str
    color: str
    earned: bool
    earned_at: datetime | None = None


class AnswerResult(BaseModel):
    is_correct: bool
    task_completed: bool
    selected: ProvinceOption | None
    direction: str | None = None
    bearing_degrees: int | None = None
    distance_km: float | None = None
    are_neighbours: bool | None = None
    same_region: bool | None = None
    target_region: str | None = None
    feedback: str
    points_earned: int = 0
    streak: int
    session: SessionSummary
    revealed_target: ProvinceDetail | None = None
    new_badges: list[BadgeOut] = Field(default_factory=list)
    attempt_id: str


#ai


class AIRequest(BaseModel):
    task_id: str = Field(min_length=8, max_length=64)
    intent: IntentKey = "hint"
    question: str | None = Field(default=None, max_length=500)
    selected_plate: int | None = Field(default=None, ge=1, le=81)
    hints_used: int = Field(default=0, ge=0, le=50)

    @field_validator("question")
    @classmethod
    def clean_question(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.strip().split())
        return value or None


class AISource(BaseModel):
    category: str
    category_label: str
    title: str
    snippet: str
    verified: bool = True


class AIResponse(BaseModel):
    answer: str
    provider: str
    model: str | None = None
    safe: bool
    target_revealed: bool
    sources: list[AISource] = Field(default_factory=list)
    followups: list[str] = Field(default_factory=list)
    hint_used: bool = True
    latency_ms: int


#ilerleme


class OverviewStats(BaseModel):
    attempts: int
    correct: int
    accuracy: int
    total_response_seconds: float
    average_response_seconds: float
    hints_used: int
    provinces_discovered: int
    provinces_total: int
    sessions_completed: int


class RegionProgress(BaseModel):
    key: str
    name: str
    color: str
    completed: int
    total: int
    percent: int
    attempts: int
    accuracy: int


class CategoryProgress(BaseModel):
    key: str
    label: str
    attempts: int
    correct: int
    accuracy: int
    strength: str


class ProvincePerformanceOut(BaseModel):
    plate_code: int
    name: str
    region: str
    region_label: str
    attempts: int
    correct: int
    accuracy: int
    avg_response_seconds: float


class ConfusionOut(BaseModel):
    target: ProvinceOption
    selected: ProvinceOption
    count: int


class AttemptOut(BaseModel):
    id: str
    target: ProvinceOption
    selected: ProvinceOption | None
    mode: GameMode
    category: CategoryKey
    is_correct: bool
    response_seconds: float
    created_at: datetime


class AdaptationOut(BaseModel):
    difficulty: int
    difficulty_label: str
    focus_region: str
    focus_region_label: str
    focus_category: str
    focus_category_label: str
    message: str
    next_step_tip: str


class ProgressDashboard(BaseModel):
    learner: LearnerOut
    level: LevelInfo
    overview: OverviewStats
    regions: list[RegionProgress]
    categories: list[CategoryProgress]
    difficult_provinces: list[ProvincePerformanceOut]
    confusions: list[ConfusionOut]
    badges: list[BadgeOut]
    recent_attempts: list[AttemptOut]
    adaptation: AdaptationOut
    recommended_mode: GameMode


class AttemptHistoryOut(BaseModel):
    attempts: list[AttemptOut]
    total: int


class HealthOut(BaseModel):
    status: str
    database: bool
    version: str
    environment: str
    pgvector: bool
    ai_configured: bool
    timestamp: datetime
