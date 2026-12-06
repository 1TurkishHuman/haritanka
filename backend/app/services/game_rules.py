from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from ..constants import CATEGORY_LABELS, DIFFICULTY_LABELS, REGION_LABELS
from ..models import Province
from .embeddings import normalize_text

EARTH_RADIUS_KM = 6371.0088

_DIRECTIONS_8 = (
    "kuzey",
    "kuzeydoğu",
    "doğu",
    "güneydoğu",
    "güney",
    "güneybatı",
    "batı",
    "kuzeybatı",
)

_DIRECTION_DISPLAY = {
    "kuzey": "kuzey",
    "kuzeydoğu": "kuzeydoğu",
    "doğu": "doğu",
    "güneydoğu": "güneydoğu",
    "güney": "güney",
    "güneybatı": "güneybatı",
    "batı": "batı",
    "kuzeybatı": "kuzeybatı",
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return EARTH_RADIUS_KM * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def bearing_degrees(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Kuzeyden saat yönünde yatay düzlem açısı."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_lambda = math.radians(lon2 - lon1)
    y = math.sin(delta_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(
        delta_lambda
    )
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def direction_label(degrees_value: float) -> str:
    return _DIRECTIONS_8[int((degrees_value + 22.5) // 45.0) % 8]


def direction_between(origin: Province, destination: Province) -> tuple[str, float, float]:
    bearing = bearing_degrees(
        origin.latitude, origin.longitude, destination.latitude, destination.longitude
    )
    distance = haversine_km(
        origin.latitude, origin.longitude, destination.latitude, destination.longitude
    )
    return direction_label(bearing), bearing, distance


def elevation_band(meters: int) -> str:
    if meters < 200:
        return "0–199 metre (yeşil kıyı kuşağı)"
    if meters < 500:
        return "200–499 metre (alçak tepeler)"
    if meters < 1000:
        return "500–999 metre (orta yükselti)"
    if meters < 1500:
        return "1.000–1.499 metre (yüksek platolar)"
    if meters < 2000:
        return "1.500–1.999 metre (dağlık kuşak)"
    return "2.000 metre ve üzeri (yüksek dağlar)"


def _target_leaked(text: str, target: Province) -> bool:
    target_token = normalize_text(target.name)
    if not target_token:
        return False
    normalized = normalize_text(text)
    return bool(re.search(rf"\b{re.escape(target_token)}\b", normalized))


def _generic_safe_prompt() -> str:
    return (
        "Haritadaki komşu il sınırlarını, yön oklarını ve bölge konumunu birlikte incele. "
        "Aradığın ili bulmak için önce kuzey-güney, sonra doğu-batı doğrultusunda daralt."
    )


def _coast_phrase(target: Province) -> str:
    if not target.sea:
        return "Denize kıyısı olmayan bir il."
    return f"Denize kıyısı var: {target.sea}."


def _neighbour_relations(target: Province, count: int = 2) -> list[str]:
    neighbours = sorted(target.neighbours, key=lambda item: item.plate_code)
    if not neighbours:
        return []
    shifted = neighbours[target.plate_code % len(neighbours):] + neighbours[: target.plate_code % len(neighbours)]
    selected = shifted[:count]
    relations: list[str] = []
    for neighbour in selected:
        direction, _, _ = direction_between(neighbour, target)
        relations.append(f"{neighbour.name} ilinin {direction} yönünde")
    return relations


def relation_sentence(target: Province, difficulty: int) -> str:
    count = 1 if difficulty == 1 else 2 if difficulty == 2 else 2
    relations = _neighbour_relations(target, count=count)
    if not relations:
        return "Komşu il sınırlarını ve denize göre konumunu incele."
    if len(relations) == 1:
        return f"Aradığın il, {relations[0]} yer alıyor."
    return f"Aradığın il, {relations[0]} ve {relations[1]} yer alıyor."


def _region_phrase(target: Province, difficulty: int) -> str:
    if difficulty > 2:
        return "Türkiye'nin dilsiz haritasındasın."
    return f"{REGION_LABELS[target.region]} Bölgesi'nde bir il arıyorsun."


def build_city_finder_prompt(target: Province, category: str, difficulty: int) -> str:
    """İpucu istemini hedef ilin adını sızdırmadan üretir."""
    region = _region_phrase(target, difficulty)
    relation = relation_sentence(target, difficulty)
    coast = _coast_phrase(target)

    if category == "yon_bolge_komsular":
        core = (
            f"{region} {relation} {coast} "
            "Pusula yönlerini kullanarak haritada doğru noktayı işaretle."
        )
        if difficulty == 3:
            core += f" Ek ipucu: {target.riddle_economy}"
    elif category == "turizm_ve_ekonomi":
        core = (
            f"{region} Ekonomi ve kültür ipucu: {target.riddle_economy} "
            f"Doğal ve tarihî ipucu: {target.riddle_tourism} "
        )
        if difficulty >= 2:
            core += f"{relation} {coast} "
        core += "Bu ipuçlarını haritadaki konumla eşleştir."
    elif category == "harita_kavramlari":
        core = (
            f"{region} Yükselti katmanında aranan il {elevation_band(target.elevation_m)} "
            f"rengine yakın. {coast} {relation} "
            "Ölçek ve katman bilgisini kullanarak haritada il sınırlarını karşılaştır."
        )
        if difficulty >= 2:
            core += f" {target.riddle_tourism}"
    else:  # pragma: no cover - şemada kategori kısıtlı
        core = f"{region} {relation} {coast}"

    prompt = " ".join(core.split())
    if _target_leaked(prompt, target):
        prompt = f"{_generic_safe_prompt()} {relation} {coast}"
    if _target_leaked(prompt, target):
        prompt = _generic_safe_prompt()
    return prompt


def build_drag_drop_prompt(target: Province, difficulty: int) -> str:
    if difficulty == 1:
        return (
            f"“{target.name}” kartını, {REGION_LABELS[target.region]} Bölgesi'ndeki "
            "doğru il sınırına sürükle. Yakınlaştırarak komşu sınırları inceleyebilirsin."
        )
    if difficulty == 2:
        return (
            f"“{target.name}” kartını, komşu illerin yönlerini kullanarak haritadaki "
            "doğru konuma yerleştir."
        )
    return (
        f"“{target.name}” kartını dilsiz haritada doğru konuma yerleştir. "
        "Kıyı şeridi, yükselti ve komşu sınırlar sana rehberlik etsin."
    )


def build_clue_chips(target: Province, category: str, difficulty: int, mode: str) -> list[str]:
    chips = [CATEGORY_LABELS.get(category, category), DIFFICULTY_LABELS.get(difficulty, str(difficulty))]
    if difficulty <= 2:
        chips.append(REGION_LABELS[target.region])
    if mode == "city_finder":
        chips.append("Pusula ipucu")
    else:
        chips.append("Sürükle-bırak")
    if target.sea:
        chips.append("Kıyı ili")
    return chips


def classify_accuracy(accuracy: float) -> str:
    if accuracy >= 0.8:
        return "Güçlü"
    if accuracy >= 0.55:
        return "Gelişiyor"
    return "Destek gerekli"


@dataclass
class AnswerEvaluation:
    is_correct: bool
    selected: Province
    target: Province
    direction: str | None
    bearing: int | None
    distance_km: float | None
    are_neighbours: bool | None
    same_region: bool | None
    target_region: str | None
    feedback: str


def evaluate_answer(
    target: Province,
    selected: Province,
    difficulty: int,
) -> AnswerEvaluation:
    """
    Cevabın doğruluğu yalnızca deterministik veriyle belirlenir.

    Ground truth: SVG'deki il kimliğiyle eşleşen plaka kodu. LLM bu kararın
    hiçbir aşamasına katılmaz. Yanlış cevapta pusula yönü ve mesafe yalnızca
    pedagojik yönlendirme için hesaplanır; hedef ilin adı açıklanmaz.
    """
    is_correct = target.id == selected.id
    if is_correct:
        return AnswerEvaluation(
            is_correct=True,
            selected=selected,
            target=target,
            direction=None,
            bearing=None,
            distance_km=0.0,
            are_neighbours=False,
            same_region=True,
            target_region=REGION_LABELS[target.region],
            feedback=(
                f"Doğru! {target.name}, {REGION_LABELS[target.region]} Bölgesi'nde yer alıyor. "
                f"Bölgedeki konumunu haritada inceleyerek öğrenmeyi kalıcılaştır."
            ),
        )

    direction, bearing, distance = direction_between(selected, target)
    neighbour_ids = {neighbour.id for neighbour in target.neighbours}
    are_neighbours = selected.id in neighbour_ids
    same_region = selected.region == target.region

    if are_neighbours:
        relation = (
            f"Seçtiğin {selected.name}, hedefe komşu bir il. "
            f"Hedef, bu ilin {direction} yönünde ve yaklaşık {round(distance)} km uzakta."
        )
    elif same_region:
        relation = (
            f"Seçtiğin {selected.name} hedefle aynı bölgede yer alıyor; ancak doğru il değil. "
            f"Hedef, seçtiğin ilin {direction} yönünde ve yaklaşık {round(distance)} km uzakta."
        )
    else:
        relation = (
            f"Seçtiğin {selected.name} doğru değil. "
            f"Hedef il, buradan {direction} yönünde ve yaklaşık {round(distance)} km uzakta."
        )

    if difficulty == 1:
        relation += f" Hedef, {REGION_LABELS[target.region]} Bölgesi'nde."
        region_hint = REGION_LABELS[target.region]
    else:
        region_hint = None

    if distance < 120 and difficulty <= 2:
        relation += " Çok yaklaştın; komşu sınırları dikkatlice incele."
    elif distance > 700 and difficulty <= 2:
        relation += " Önce doğru coğrafi bölgeye yaklaşmaya çalış."

    return AnswerEvaluation(
        is_correct=False,
        selected=selected,
        target=target,
        direction=direction,
        bearing=int(round(bearing)) % 360,
        distance_km=round(distance, 1),
        are_neighbours=are_neighbours,
        same_region=same_region,
        target_region=region_hint,
        feedback=relation,
    )


def xp_for_correct(difficulty: int, response_ms: int, current_streak: int) -> int:
    from ..config import settings

    base = settings.xp_per_correct_base + max(0, difficulty - 1) * 5
    speed_bonus = 4 if response_ms and response_ms <= 9_000 else 2 if response_ms <= 18_000 else 0
    streak_bonus = min(5, max(0, current_streak))
    return base + speed_bonus + streak_bonus


def safe_context_for_prompt(target: Province, selected: Province | None = None) -> dict[str, Any]:
    """LLM'e verilen bağlam. Cevap adı yalnızca reveal_answer açıkken kullanılabilir."""
    payload: dict[str, Any] = {
        "hedef_il": target.name,
        "bolge": REGION_LABELS[target.region],
        "yukselti_m": target.elevation_m,
        "deniz": target.sea,
        "komsular": [neighbour.name for neighbour in target.neighbours],
        "yeryuzu_sekilleri": target.geography,
        "iklim": target.climate,
        "ekonomi": target.economy,
        "turizm": target.tourism,
        "kultur": target.culture,
        "ekonomi_ipucu": target.riddle_economy,
        "turizm_ipucu": target.riddle_tourism,
    }
    if selected is not None:
        direction, _, distance = direction_between(selected, target)
        payload["yanlis_secim"] = selected.name
        payload["hedefin_yanlis_secime_gore_yonu"] = direction
        payload["yaklasik_mesafe_km"] = round(distance)
    return payload
