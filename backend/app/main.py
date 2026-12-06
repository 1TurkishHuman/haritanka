from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from .config import settings
from . import database
from .database import (
    SessionLocal,
    database_is_healthy,
    engine,
    init_db,
    wait_for_database,
)
from .routers import ai_hint, game, user_progress
from .schemas import HealthOut
from .seed_data import seed_database

logger = logging.getLogger("harita_pusulasi")

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)


def _bootstrap_database() -> None:
    wait_for_database(
        max_attempts=max(1, settings.db_wait_attempts),
        delay_seconds=max(0.1, settings.db_wait_delay_seconds),
    )
    init_db()
    if not settings.seed_data:
        logger.info("SEED_DATA kapalı; mevcut coğrafya verisi kullanılacak.")
        return

    db = SessionLocal()
    try:
        seed_database(db)
        logger.info("Coğrafya verisi, komşuluk grafiği, RAG kartları ve rozetler hazır.")
    except Exception:
        db.rollback()
        logger.exception("Başlangıç verisi yüklenemedi.")
        raise
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Harita Pusulası API başlatılıyor (%s).", settings.environment)
    _bootstrap_database()
    yield
    engine.dispose()
    logger.info("Harita Pusulası API kapatıldı.")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Türkiye haritası üzerinde çalışan, uyarlanabilir ve yapay zekâ destekli "
        "coğrafya öğrenme oyununun deterministik doğrulama API'si. Cevap doğruluğu "
        "yalnızca plaka kodu, il kimliği, komşuluk grafiği ve koordinat verisiyle "
        "hesaplanır; dil modeli doğrulama kararına katılmaz."
    ),
    lifespan=lifespan,
    contact={
        "name": "Harita Pusulası",
        "url": "https://github.com/",
    },
    license_info={"name": "Eğitim amaçlı açık kaynak"},
    openapi_tags=[
        {"name": "Oyun", "description": "Oturum, görev, cevap ve bulmaca uçları."},
        {"name": "Yapay Zekâ", "description": "Güvenli RAG ipuçları ve açıklamalar."},
        {"name": "Öğrenciler", "description": "Profil, ilerleme ve deneme geçmişi."},
        {"name": "Sistem", "description": "Sağlık ve meta bilgileri."},
    ],
)

if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["Content-Length"],
        max_age=600,
    )

if settings.allowed_host_list != ["*"]:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.allowed_host_list,
    )

app.add_middleware(GZipMiddleware, minimum_size=900)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["X-API-Version"] = settings.app_version
    if request.url.path.startswith(settings.api_v1_prefix):
        response.headers.setdefault("Cache-Control", "no-store")
    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


def _health_payload() -> HealthOut:
    database_ok = database_is_healthy()
    return HealthOut(
        status="ok" if database_ok else "degraded",
        database=database_ok,
        version=settings.app_version,
        environment=settings.environment,
        pgvector=database.PGVECTOR_READY,
        ai_configured=settings.llm_configured,
        timestamp=datetime.now(timezone.utc),
    )


@app.get("/", tags=["Sistem"], summary="API kök bilgisi")
def root() -> dict:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": f"{settings.api_v1_prefix}/health",
        "api": settings.api_v1_prefix,
        "message": "Harita Pusulası hazır. Türkiye'yi keşfetmeye başla!",
    }


@app.get(
    f"{settings.api_v1_prefix}/health",
    response_model=HealthOut,
    tags=["Sistem"],
    summary="Uygulama ve veritabanı sağlık durumu",
)
def health() -> HealthOut:
    return _health_payload()


@app.get(
    "/health",
    response_model=HealthOut,
    include_in_schema=False,
    summary="Kapsayıcı sağlık kontrolü",
)
def container_health() -> HealthOut:
    return _health_payload()


app.include_router(game.router, prefix=settings.api_v1_prefix)
app.include_router(ai_hint.router, prefix=settings.api_v1_prefix)
app.include_router(user_progress.router, prefix=settings.api_v1_prefix)
