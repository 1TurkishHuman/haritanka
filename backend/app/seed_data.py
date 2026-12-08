from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from .constants import REGION_LABELS
from .models import (
    Badge,
    GeographyKnowledge,
    Province,
    province_neighbours,
)
from .services.embeddings import embed_texts, extract_keywords, normalize_text


@dataclass(frozen=True)
class ProvinceSeed:
    plate_code: int
    name: str
    region: str
    elevation_m: int
    sea: str | None
    landforms: str
    economy: str
    tourism: str
    culture: str
    clue_economy: str
    clue_tourism: str


# Coğrafi veriler koddan ayrı tutulur; mevcut veri içeriği korunmuştur.
DATA_DIR = Path(__file__).resolve().parent / "data"


def _load_json(filename: str):
    with (DATA_DIR / filename).open(encoding="utf-8") as file:
        return json.load(file)


NEIGHBOURS: dict[str, list[str]] = _load_json("neighbours.json")

# İl sınırlarının geometrik merkezine yakın WGS84 koordinatları.
COORDINATES: dict[str, tuple[float, float]] = {
    name: tuple(coords) for name, coords in _load_json("coordinates.json").items()
}


PROVINCES: tuple[ProvinceSeed, ...] = tuple(
    ProvinceSeed(**item) for item in _load_json("provinces.json")
)

BADGES: tuple[dict, ...] = (
    {"code": "first_correct", "title": "İlk Adım", "description": "İlk doğru cevabını vererek haritaya adım attın.", "icon": "🌱", "color": "#4d9b62", "sort_order": 1},
    {"code": "correct_10", "title": "Harita Kaşifi", "description": "10 soruyu doğru cevapladın.", "icon": "🧭", "color": "#2a9d8f", "sort_order": 2},
    {"code": "correct_25", "title": "Şehir Dedektifi", "description": "25 soruyu doğru cevapladın.", "icon": "🔎", "color": "#4f7dd9", "sort_order": 3},
    {"code": "correct_50", "title": "Coğrafya Yıldızı", "description": "50 soruyu doğru cevapladın.", "icon": "⭐", "color": "#c59a32", "sort_order": 4},
    {"code": "streak_3", "title": "Seri Başladı", "description": "Üst üste 3 doğru cevap verdin.", "icon": "🔥", "color": "#e98a47", "sort_order": 5},
    {"code": "streak_5", "title": "Pusula Ateşi", "description": "Üst üste 5 doğru cevap verdin.", "icon": "🚀", "color": "#c46868", "sort_order": 6},
    {"code": "region_complete", "title": "Bölge Fatihi", "description": "Bir coğrafi bölgedeki tüm illeri doğru buldun.", "icon": "🗺️", "color": "#8267bd", "sort_order": 7},
    {"code": "difficulty_3", "title": "Pusula Ustası", "description": "3. zorluk düzeyine ulaştın.", "icon": "🏔️", "color": "#926349", "sort_order": 8},
    {"code": "no_hint_5", "title": "Kendi Pusulam", "description": "5 doğru cevabı ipucu kullanmadan tamamladın.", "icon": "✨", "color": "#4f7dd9", "sort_order": 9},
    {"code": "explorer_all_regions", "title": "Türkiye Turu", "description": "Yedi coğrafi bölgenin her birinde en az bir ili keşfettin.", "icon": "🧳", "color": "#c59a32", "sort_order": 10},
)


REGION_CLIMATE: dict[str, str] = {
    "marmara": "Marmara geçiş iklimi görülür; kışlar serin ve yağışlı, yazlar ılık ve sıcaktır. Bitki örtüsünde makiler ve ormanlar yer alır.",
    "ege": "Akdeniz iklimi egemendir; yazlar sıcak ve kurak, kışlar ılık ve yağışlıdır. Kıyıda maki, iç kesimde orman ve step görülür.",
    "akdeniz": "Akdeniz iklimi görülür; yazlar sıcak ve kurak, kışlar ılık ve yağışlıdır. Kıyıda maki, yükseklerde orman yaygındır.",
    "ic_anadolu": "Karasal iklim görülür; yazlar sıcak ve kurak, kışlar soğuk ve kar yağışlıdır. Bozkır, ilin belirgin bitki örtüsüdür.",
    "karadeniz": "Her mevsim yağışlı Karadeniz iklimi görülür; yazlar serin, kışlar ılıktır. Yoğun ormanlar ve yayla çayırları yaygındır.",
    "dogu_anadolu": "Sert karasal iklim görülür; kışlar uzun, soğuk ve karlı, yazlar serin geçer. Yüksek platolarda çayır ve step görülür.",
    "guneydogu_anadolu": "Sıcak ve kurak yazlarla belirgin karasal iklim görülür; kışlar nispeten ılıktır. Bozkır ve kurakçıl bitki örtüsü yaygındır.",
}


def _direction_between(lat1: float, lon1: float, lat2: float, lon2: float) -> str:
    """Basit 8 yönlü pusula yönü (yaklaşık eğitim amaçlı)."""
    dy = lat2 - lat1
    dx = math.cos(math.radians((lat1 + lat2) / 2.0)) * (lon2 - lon1)
    angle = (math.degrees(math.atan2(dx, dy)) + 360.0) % 360.0
    names = ["kuzey", "kuzeydoğu", "doğu", "güneydoğu", "güney", "güneybatı", "batı", "kuzeybatı"]
    return names[int((angle + 22.5) // 45.0) % 8]


def _build_knowledge(seed: ProvinceSeed) -> list[GeographyKnowledge]:
    lat, lon = COORDINATES[seed.name]
    neighbours = NEIGHBOURS[seed.name]
    coast_text = (
        f"Denize kıyısı vardır: {seed.sea}." if seed.sea else "Denize kıyısı yoktur."
    )
    neighbour_directions = []
    for name in neighbours[:4]:
        nlat, nlon = COORDINATES[name]
        neighbour_directions.append(f"{name} ({_direction_between(lat, lon, nlat, nlon)})")
    climate = REGION_CLIMATE[seed.region]
    if seed.elevation_m >= 1500:
        climate += " Yüksek rakım nedeniyle kışlar daha sert, yazlar daha serin geçer."

    map_content = (
        f"{seed.name}, {REGION_LABELS[seed.region]} Bölgesi'nde yer alır. "
        f"İl merkezi yaklaşık {seed.elevation_m} metre yükseltidedir. "
        f"{seed.landforms} {coast_text} Coğrafi konumu yaklaşık {lat:.2f}° kuzey, "
        f"{lon:.2f}° doğudur. {climate} "
        "Harita okurken bölge rengi, il sınırları, yükselti basamakları ve komşu illerin "
        "konumu birlikte değerlendirilmelidir."
    )
    neighbour_content = (
        f"{seed.name}, {REGION_LABELS[seed.region]} Bölgesi'nin bir parçasıdır. "
        f"Komşu illeri: {', '.join(neighbours)}. "
        f"Yaklaşık yön konumları: {', '.join(neighbour_directions)}. "
        f"{coast_text} İlin deniz kıyısındaki konumu ve komşulukları, harita üzerinde "
        "yön çalışırken güvenilir referanslardır."
    )
    economy_content = (
        f"{seed.name}: {seed.landforms} {seed.economy} "
        f"Turizm ve kültürel değerler: {seed.tourism} "
        f"Yerel kültür: {seed.culture}"
    )
    base_keywords = [
        seed.name,
        REGION_LABELS[seed.region],
        "Türkiye",
        *neighbours,
        *(seed.sea.split(" ve ") if seed.sea else []),
    ]
    entries = [
        ("harita_kavramlari", "Konum, yükselti ve harita okuma", map_content),
        ("yon_bolge_komsular", "Bölge, yön ve komşuluklar", neighbour_content),
        ("turizm_ve_ekonomi", "Ekonomi, turizm ve kültür", economy_content),
    ]
    chunks: list[GeographyKnowledge] = []
    for category, title, content in entries:
        keyword_list = extract_keywords(" ".join([title, content]), extra=base_keywords)
        chunks.append(
            GeographyKnowledge(
                category=category,
                title=f"{seed.name} • {title}",
                content=content,
                keywords=keyword_list,
                source="Haritanka doğrulanmış coğrafya veri seti",
            )
        )
    return chunks


def _upsert_badges(db: Session) -> None:
    for badge_data in BADGES:
        badge = db.scalar(select(Badge).where(Badge.code == badge_data["code"]))
        if badge is None:
            badge = Badge(**badge_data)
            db.add(badge)
            continue
        for key, value in badge_data.items():
            setattr(badge, key, value)


def _sync_pgvector(db: Session) -> None:
    from .database import PGVECTOR_READY

    if not PGVECTOR_READY:
        return
    db.execute(
        text(
            "UPDATE geography_knowledge "
            "SET embedding_vec = (embedding::text)::vector "
            "WHERE embedding IS NOT NULL"
        )
    )


def seed_database(db: Session) -> None:
    """81 il, komşuluk grafiği, RAG bilgi kartları ve rozetleri idempotent biçimde yükler."""
    from .database import engine

    if engine.dialect.name == "postgresql":
        try:
            db.execute(text("SELECT pg_advisory_xact_lock(98431276)"))
        except Exception:
            pass

    existing = {province.name: province for province in db.scalars(select(Province)).all()}
    for item in PROVINCES:
        lat, lon = COORDINATES[item.name]
        province = existing.get(item.name)
        if province is None:
            province = Province(plate_code=item.plate_code, name=item.name, slug="")
            db.add(province)
        province.plate_code = item.plate_code
        province.name = item.name
        province.slug = normalize_text(item.name).replace(" ", "-")
        province.region = item.region
        province.latitude = lat
        province.longitude = lon
        province.elevation_m = item.elevation_m
        province.is_coastal = bool(item.sea)
        province.sea = None if item.sea in (None, "None") else item.sea
        province.summary = (
            f"{item.name}, {REGION_LABELS[item.region]} Bölgesi'nde yer alır. "
            f"{item.landforms}"
        )
        province.geography = item.landforms
        province.climate = REGION_CLIMATE[item.region]
        province.economy = item.economy
        province.tourism = item.tourism
        province.culture = item.culture
        province.riddle_economy = item.clue_economy
        province.riddle_tourism = item.clue_tourism
        province.keywords = extract_keywords(
            " ".join(
                [
                    item.name,
                    REGION_LABELS[item.region],
                    item.landforms,
                    item.economy,
                    item.tourism,
                    item.culture,
                    *NEIGHBOURS[item.name],
                ]
            )
        )

    _upsert_badges(db)
    db.flush()

    by_name = {province.name: province for province in db.scalars(select(Province)).all()}
    db.execute(delete(province_neighbours))
    seen: set[tuple[int, int]] = set()
    for name, names in NEIGHBOURS.items():
        for neighbour_name in names:
            a = by_name[name].id
            b = by_name[neighbour_name].id
            pair = tuple(sorted((a, b)))
            if pair in seen:
                continue
            seen.add(pair)
            db.execute(
                province_neighbours.insert().values(province_id=a, neighbour_id=b)
            )
            db.execute(
                province_neighbours.insert().values(province_id=b, neighbour_id=a)
            )

    # Bilgi kartları: aynı il + kategori için tek kayıt tutulur.
    existing_chunks = {
        (chunk.province_id, chunk.category): chunk
        for chunk in db.scalars(select(GeographyKnowledge)).all()
    }
    # Tüm kartları tek model çağrısında, küçük batch'ler halinde vektörleştir.
    pending_chunks = []
    for item in PROVINCES:
        province = by_name[item.name]
        for chunk in _build_knowledge(item):
            chunk.province_id = province.id
            pending_chunks.append(chunk)

    vectors = embed_texts([chunk.content for chunk in pending_chunks], text_type="passage")
    for chunk, vector in zip(pending_chunks, vectors, strict=True):
        chunk.embedding = vector
        existing_chunk = existing_chunks.get((chunk.province_id, chunk.category))
        if existing_chunk is None:
            db.add(chunk)
        else:
            existing_chunk.title = chunk.title
            existing_chunk.content = chunk.content
            existing_chunk.keywords = chunk.keywords
            existing_chunk.source = chunk.source
            existing_chunk.embedding = chunk.embedding

    db.flush()
    _sync_pgvector(db)
    db.commit()


def data_version() -> str:
    return "2026.10-r1"


def knowledge_count(db: Session) -> int:
    return int(db.scalar(select(text("count(*)")).select_from(GeographyKnowledge)) or 0)
