from __future__ import annotations

from typing import Final

CATEGORY_LABELS: Final[dict[str, str]] = {
    "harita_kavramlari": "Harita Kavramları",
    "yon_bolge_komsular": "Yön, Bölge ve Komşular",
    "turizm_ve_ekonomi": "Turizm ve Ekonomi",
}

CATEGORY_DESCRIPTIONS: Final[dict[str, str]] = {
    "harita_kavramlari": "Ölçek, lejant, yükselti ve harita katmanlarını okuma.",
    "yon_bolge_komsular": "Ana-ara yönler, 7 bölge, denizler ve komşu iller.",
    "turizm_ve_ekonomi": "Doğal ve tarihî semboller, tarım, sanayi ve yerel kültür.",
}

MODE_LABELS: Final[dict[str, str]] = {
    "city_finder": "Tıkla ve Bul",
    "drag_drop": "Sürükle ve Yerleştir",
}

MODE_DESCRIPTIONS: Final[dict[str, str]] = {
    "city_finder": "İpucundaki ili haritada tıklayarak bul.",
    "drag_drop": "İl kartlarını doğru konumlara sürükle veya dokunarak yerleştir.",
}

REGION_LABELS: Final[dict[str, str]] = {
    "marmara": "Marmara",
    "ege": "Ege",
    "akdeniz": "Akdeniz",
    "ic_anadolu": "İç Anadolu",
    "karadeniz": "Karadeniz",
    "dogu_anadolu": "Doğu Anadolu",
    "guneydogu_anadolu": "Güneydoğu Anadolu",
}

REGION_COLORS: Final[dict[str, str]] = {
    "marmara": "#4f7dd9",
    "ege": "#2a9d8f",
    "akdeniz": "#e98a47",
    "ic_anadolu": "#c59a32",
    "karadeniz": "#4d9b62",
    "dogu_anadolu": "#8267bd",
    "guneydogu_anadolu": "#c46868",
}

DIFFICULTY_LABELS: Final[dict[int, str]] = {
    1: "Keşifçi",
    2: "Yol Bulucu",
    3: "Pusula Ustası",
}

DIFFICULTY_DESCRIPTIONS: Final[dict[int, str]] = {
    1: "Bölge renkleri ve somut ipuçlarıyla tanış.",
    2: "Komşuluk, yön ve bölge ilişkilerini kullan.",
    3: "Tüm Türkiye'de dilsiz harita ve çıkarım soruları.",
}

AI_INTENTS: Final[set[str]] = {"hint", "question", "feedback", "explain"}

KNOWLEDGE_LEVEL_MIN: Final[int] = 1
KNOWLEDGE_LEVEL_MAX: Final[int] = 4

KNOWLEDGE_LEVEL_LABELS: Final[dict[int, str]] = {
    1: "Yeni Kaşif",
    2: "Gezgin",
    3: "Seyyah",
    4: "Piri Reis",
}

SEA_DIRECTIONS: Final[dict[str, str]] = {
    "Karadeniz": "kuzey",
    "Ege Denizi": "batı",
    "Akdeniz": "güney",
    "Marmara Denizi": "kuzeybatı",
}
