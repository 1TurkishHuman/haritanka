from __future__ import annotations

import logging
import time
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


def _build_engine() -> Engine:
    kwargs: dict = {
        "pool_pre_ping": True,
        "future": True,
    }
    if settings.database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = settings.db_pool_size
        kwargs["max_overflow"] = settings.db_max_overflow
    return create_engine(settings.database_url, **kwargs)


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

# pgvector eklentisi varsa semantik aramayı açar. Uygulama bu olmadan da çalışır.
PGVECTOR_READY = False


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def wait_for_database(max_attempts: int = 30, delay_seconds: float = 2.0) -> None:
    """Docker başlangıcında veritabanının hazır olmasını bekler."""
    last_error: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            logger.info("Veritabanı bağlantısı hazır (%s. deneme).", attempt)
            return
        except Exception as exc:  # pragma: no cover - ortama bağlı
            last_error = exc
            logger.warning(
                "Veritabanı henüz hazır değil (%s/%s): %s",
                attempt,
                max_attempts,
                str(exc).splitlines()[0][:180],
            )
            time.sleep(delay_seconds)
    raise RuntimeError("Veritabanına bağlanılamadı.") from last_error


def initialize_vector_support() -> bool:
    """
    pgvector'ı güvenli biçimde etkinleştirir.

    Eklenti kurulamıyorsa uygulama çökmez; rag_service otomatik olarak
    hibrit PostgreSQL tam metin + anahtar kelime aramasına düşer.
    """
    global PGVECTOR_READY
    PGVECTOR_READY = False

    if engine.dialect.name != "postgresql":
        logger.info("PostgreSQL dışı veritabanı kullanılıyor; pgvector devre dışı.")
        return False

    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            extension = connection.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).scalar()
            if not extension:
                logger.warning("pgvector eklentisi bulunamadı; hibrit arama kullanılacak.")
                return False

            connection.execute(
                text(
                    "ALTER TABLE geography_knowledge "
                    f"ADD COLUMN IF NOT EXISTS embedding_vec vector({settings.embedding_dim})"
                )
            )
            # Eski kayıtların vektörlerini JSON alanından güvenli biçimde doldur.
            connection.execute(
                text(
                    "UPDATE geography_knowledge "
                    "SET embedding_vec = (embedding::text)::vector "
                    "WHERE embedding IS NOT NULL AND embedding_vec IS NULL"
                )
            )
            connection.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_geography_knowledge_embedding_vec "
                    "ON geography_knowledge USING hnsw (embedding_vec vector_cosine_ops)"
                )
            )
        PGVECTOR_READY = True
        logger.info("pgvector semantik arama etkin.")
    except Exception as exc:  # pragma: no cover - eklenti/izin bağımlı
        logger.warning("pgvector etkinleştirilemedi, hibrit arama kullanılacak: %s", exc)
        PGVECTOR_READY = False
    return PGVECTOR_READY


def init_db() -> None:
    from . import models  # noqa: F401 - modellerin metadata'ya kaydı için

    Base.metadata.create_all(bind=engine)
    initialize_vector_support()


def database_is_healthy() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
