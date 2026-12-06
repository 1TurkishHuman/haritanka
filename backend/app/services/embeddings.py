from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections import Counter

from ..config import settings

_WORD_RE = re.compile(r"[a-z0-9]+")
_TRANSLATION = str.maketrans(
    {
        "ı": "i",
        "ş": "s",
        "ğ": "g",
        "ü": "u",
        "ö": "o",
        "ç": "c",
        "â": "a",
        "î": "i",
        "û": "u",
    }
)
_STOPWORDS = {
    "acaba", "ama", "ancak", "bir", "bize", "bu", "bunun", "da", "daha", "de",
    "defa", "diye", "en", "gibi", "hangi", "hakkinda", "hem", "her", "icin",
    "ile", "il", "ili", "ilin", "ise", "kez", "ki", "kim", "mi", "mu", "mü",
    "nasil", "ne", "neden", "nerede", "neresi", "o", "olan", "olarak", "oldugu",
    "olur", "sadece", "sen", "siz", "şu", "tum", "ve", "veya", "ya", "yani",
}


def normalize_text(value: str) -> str:
    """Türkçe karakterleri sadeleştirir; arama ve anahtar kelime için ortak biçim üretir."""
    if not value:
        return ""
    value = value.replace("İ", "i").replace("I", "ı").lower()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.translate(_TRANSLATION)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def tokenize(value: str) -> list[str]:
    normalized = normalize_text(value)
    return [
        token
        for token in _WORD_RE.findall(normalized)
        if len(token) > 1 and token not in _STOPWORDS
    ]


def extract_keywords(value: str, extra: list[str] | None = None, limit: int = 36) -> list[str]:
    tokens = tokenize(value)
    if extra:
        for item in extra:
            tokens.extend(tokenize(item))
    counts = Counter(tokens)
    ordered = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return [word for word, _ in ordered[:limit]]


def _features(value: str) -> Counter[str]:
    tokens = tokenize(value)
    features: Counter[str] = Counter()
    for token in tokens:
        features[f"w:{token}"] += 1.0
    for first, second in zip(tokens, tokens[1:]):
        features[f"b:{first}_{second}"] += 0.35
    for token in tokens:
        padded = f"^{token}$"
        for index in range(max(1, len(padded) - 2)):
            features[f"c:{padded[index:index + 3]}"] += 0.15
    if not features and value:
        # Çok kısa sorularda da sıfır vektör üretme.
        features[f"raw:{normalize_text(value)[:80]}"] = 1.0
    return features


def _bucket_and_sign(feature: str) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8, person=b"harita").digest()
    number = int.from_bytes(digest, "big")
    bucket = number % settings.embedding_dim
    sign = 1.0 if (number >> 9) & 1 else -1.0
    return bucket, sign


def embed_text(value: str) -> list[float]:
    """
    Dış servis gerektirmeyen, deterministik 384 boyutlu yerel embedding.

    Normalizasyon sonrası kelime, ikili kelime ve karakter üçlüleri hashing
    tekniğiyle sabit boyutlu bir vektöre yerleştirilir. pgvector açıksa bu
    vektör veritabanında saklanır; kapalıysa JSON alanından kosinüs
    benzerliği ile yararlanılır.
    """
    vector = [0.0] * settings.embedding_dim
    for feature, weight in _features(value).items():
        bucket, sign = _bucket_and_sign(feature)
        vector[bucket] += sign * weight
    norm = math.sqrt(sum(component * component for component in vector))
    if norm == 0:
        return vector
    return [round(component / norm, 7) for component in vector]


def cosine_similarity(left: list[float] | None, right: list[float] | None) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    return float(sum(a * b for a, b in zip(left, right)))


def lexical_score(query: str, document: str, keywords: list[str] | None = None) -> float:
    query_tokens = set(tokenize(query))
    if not query_tokens:
        return 0.0
    doc_tokens = set(tokenize(document))
    if keywords:
        for keyword in keywords:
            doc_tokens.update(tokenize(keyword))
    if not doc_tokens:
        return 0.0
    overlap = len(query_tokens & doc_tokens)
    precision = overlap / len(query_tokens)
    jaccard = overlap / max(1, len(query_tokens | doc_tokens))
    phrase_bonus = 0.0
    normalized_query = normalize_text(query)
    normalized_doc = normalize_text(document)
    if len(normalized_query) > 5 and normalized_query in normalized_doc:
        phrase_bonus = 0.2
    return min(1.0, 0.65 * precision + 0.35 * jaccard + phrase_bonus)
