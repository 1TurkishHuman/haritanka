from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Table,
    Text,
    UniqueConstraint,
    Column,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


province_neighbours = Table(
    "province_neighbours",
    Base.metadata,
    Column("province_id", ForeignKey("provinces.id", ondelete="CASCADE"), primary_key=True),
    Column("neighbour_id", ForeignKey("provinces.id", ondelete="CASCADE"), primary_key=True),
)


class Province(Base):
    __tablename__ = "provinces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plate_code: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    region: Mapped[str] = mapped_column(String(40), index=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    elevation_m: Mapped[int] = mapped_column(Integer, default=0)
    is_coastal: Mapped[bool] = mapped_column(Boolean, default=False)
    sea: Mapped[str | None] = mapped_column(String(80), nullable=True)
    area_km2: Mapped[int | None] = mapped_column(Integer, nullable=True)

    summary: Mapped[str] = mapped_column(Text)
    geography: Mapped[str] = mapped_column(Text)
    climate: Mapped[str] = mapped_column(Text)
    economy: Mapped[str] = mapped_column(Text)
    tourism: Mapped[str] = mapped_column(Text)
    culture: Mapped[str] = mapped_column(Text)

    # İpuçlarında il adını sızdırmamak için ayrı, özenle yazılmış metinler.
    riddle_economy: Mapped[str] = mapped_column(Text)
    riddle_tourism: Mapped[str] = mapped_column(Text)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    neighbours: Mapped[list[Province]] = relationship(
        "Province",
        secondary=province_neighbours,
        primaryjoin=id == province_neighbours.c.province_id,
        secondaryjoin=id == province_neighbours.c.neighbour_id,
        lazy="selectin",
        backref="neighbour_of",
    )
    knowledge_chunks: Mapped[list[GeographyKnowledge]] = relationship(
        back_populates="province",
        cascade="all, delete-orphan",
    )

    @property
    def region_label(self) -> str:
        from .constants import REGION_LABELS

        return REGION_LABELS.get(self.region, self.region)


class GeographyKnowledge(Base):
    __tablename__ = "geography_knowledge"
    __table_args__ = (
        UniqueConstraint("province_id", "category", name="uq_knowledge_province_category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    province_id: Mapped[int] = mapped_column(
        ForeignKey("provinces.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = mapped_column(String(180))
    content: Mapped[str] = mapped_column(Text)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    source: Mapped[str] = mapped_column(String(180), default="Proje coğrafya veri seti")
    embedding: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    province: Mapped[Province] = relationship(back_populates="knowledge_chunks")


class Learner(Base):
    __tablename__ = "learners"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    display_name: Mapped[str] = mapped_column(String(50))
    knowledge_level: Mapped[int] = mapped_column(Integer, default=1)
    avatar: Mapped[str] = mapped_column(String(16), default="🧭")
    total_xp: Mapped[int] = mapped_column(Integer, default=0)
    current_streak: Mapped[int] = mapped_column(Integer, default=0)
    longest_streak: Mapped[int] = mapped_column(Integer, default=0)
    last_practice_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    sessions: Mapped[list[GameSession]] = relationship(
        back_populates="learner", cascade="all, delete-orphan"
    )
    performance: Mapped[list[LearnerPerformance]] = relationship(
        back_populates="learner", cascade="all, delete-orphan"
    )
    badges: Mapped[list[LearnerBadge]] = relationship(
        back_populates="learner", cascade="all, delete-orphan"
    )


class GameSession(Base):
    __tablename__ = "game_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learners.id", ondelete="CASCADE"), index=True
    )
    preferred_mode: Mapped[str | None] = mapped_column(String(30), nullable=True)
    preferred_category: Mapped[str | None] = mapped_column(String(40), nullable=True)
    difficulty: Mapped[int] = mapped_column(Integer, default=1)
    streak: Mapped[int] = mapped_column(Integer, default=0)
    max_streak: Mapped[int] = mapped_column(Integer, default=0)
    session_xp: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    correct: Mapped[int] = mapped_column(Integer, default=0)
    hints_used: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    learner: Mapped[Learner] = relationship(back_populates="sessions")
    tasks: Mapped[list[GameTask]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class GameTask(Base):
    __tablename__ = "game_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="CASCADE"), index=True
    )
    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learners.id", ondelete="CASCADE"), index=True
    )
    target_province_id: Mapped[int] = mapped_column(ForeignKey("provinces.id"), index=True)
    mode: Mapped[str] = mapped_column(String(30), index=True)
    category: Mapped[str] = mapped_column(String(40), index=True)
    difficulty: Mapped[int] = mapped_column(Integer, default=1)
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list[dict]] = mapped_column(JSON, default=list)
    focus_region: Mapped[str | None] = mapped_column(String(40), nullable=True)
    adaptation_note: Mapped[str] = mapped_column(Text, default="")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    hints_used: Mapped[int] = mapped_column(Integer, default=0)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped[GameSession] = relationship(back_populates="tasks")
    target_province: Mapped[Province] = relationship(lazy="joined")


class Attempt(Base):
    __tablename__ = "attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learners.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[str] = mapped_column(
        ForeignKey("game_tasks.id", ondelete="CASCADE"), index=True
    )
    target_province_id: Mapped[int] = mapped_column(ForeignKey("provinces.id"), index=True)
    selected_province_id: Mapped[int | None] = mapped_column(
        ForeignKey("provinces.id"), nullable=True
    )
    mode: Mapped[str] = mapped_column(String(30), index=True)
    category: Mapped[str] = mapped_column(String(40), index=True)
    difficulty: Mapped[int] = mapped_column(Integer)
    is_correct: Mapped[bool] = mapped_column(Boolean, index=True)
    response_ms: Mapped[int] = mapped_column(Integer, default=0)
    hints_used: Mapped[int] = mapped_column(Integer, default=0)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    direction: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    target_province: Mapped[Province] = relationship(foreign_keys=[target_province_id])
    selected_province: Mapped[Province | None] = relationship(
        foreign_keys=[selected_province_id]
    )


class LearnerPerformance(Base):
    __tablename__ = "learner_performance"
    __table_args__ = (
        UniqueConstraint(
            "learner_id",
            "province_id",
            "category",
            "mode",
            name="uq_performance_learner_province_category_mode",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learners.id", ondelete="CASCADE"), index=True
    )
    province_id: Mapped[int] = mapped_column(ForeignKey("provinces.id"), index=True)
    category: Mapped[str] = mapped_column(String(40), index=True)
    mode: Mapped[str] = mapped_column(String(30), index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    correct: Mapped[int] = mapped_column(Integer, default=0)
    response_ms_total: Mapped[int] = mapped_column(Integer, default=0)
    hints_total: Mapped[int] = mapped_column(Integer, default=0)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    learner: Mapped[Learner] = relationship(back_populates="performance")
    province: Mapped[Province] = relationship()


class ConfusionPair(Base):
    __tablename__ = "confusion_pairs"
    __table_args__ = (
        UniqueConstraint(
            "learner_id",
            "target_province_id",
            "selected_province_id",
            name="uq_confusion_learner_target_selected",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learners.id", ondelete="CASCADE"), index=True
    )
    target_province_id: Mapped[int] = mapped_column(ForeignKey("provinces.id"), index=True)
    selected_province_id: Mapped[int] = mapped_column(ForeignKey("provinces.id"), index=True)
    count: Mapped[int] = mapped_column(Integer, default=1)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    target_province: Mapped[Province] = relationship(foreign_keys=[target_province_id])
    selected_province: Mapped[Province] = relationship(foreign_keys=[selected_province_id])


class Badge(Base):
    __tablename__ = "badges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(250))
    icon: Mapped[str] = mapped_column(String(16), default="🏅")
    color: Mapped[str] = mapped_column(String(20), default="#c59a32")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class LearnerBadge(Base):
    __tablename__ = "learner_badges"
    __table_args__ = (
        UniqueConstraint("learner_id", "badge_id", name="uq_learner_badge"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learners.id", ondelete="CASCADE"), index=True
    )
    badge_id: Mapped[int] = mapped_column(ForeignKey("badges.id", ondelete="CASCADE"))
    earned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    learner: Mapped[Learner] = relationship(back_populates="badges")
    badge: Mapped[Badge] = relationship(lazy="joined")


class AIInteraction(Base):
    __tablename__ = "ai_interactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learners.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[str] = mapped_column(String(36), index=True)
    intent: Mapped[str] = mapped_column(String(20))
    question: Mapped[str | None] = mapped_column(Text, nullable=True)
    response: Mapped[str] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(String(30), default="fallback")
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    safety_triggered: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
