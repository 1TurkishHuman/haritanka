from __future__ import annotations
from functools import lru_cache
from sentence_transformers import SentenceTransformer
import re
import unicodedata
from collections import Counter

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


@lru_cache(maxsize=1)
def get_embedding_model():
    return SentenceTransformer(
        "intfloat/multilingual-e5-small",
        device="cpu"
    )


def embed_texts(values: list[str], text_type: str = "passage") -> list[list[float]]:
    """E5 metinlerini doğru önekle, CPU için küçük gruplar halinde kodlar."""
    if text_type not in {"query", "passage"}:
        raise ValueError("text_type query veya passage olmalıdır")
    if not values:
        return []
    embeddings = get_embedding_model().encode(
        [f"{text_type}: {value}" for value in values],
        batch_size=16,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    return embeddings.tolist()


def embed_text(value: str, text_type: str = "passage") -> list[float]:
    return embed_texts([value], text_type=text_type)[0]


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
