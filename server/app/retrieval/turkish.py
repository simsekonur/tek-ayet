"""General-purpose Turkish text normalization and lightweight suffix stemming.

Contains NO domain-specific verse shortcuts, NO hardcoded prefix tables,
NO surah/reference regexes, and NO hardcoded conversational greeting rules.
"""

from __future__ import annotations

import re

CIRCUMFLEX_MAP = str.maketrans(
    {
        "â": "a", "Â": "a",
        "î": "i", "Î": "i",
        "û": "u", "Û": "u",
        "ê": "e", "Ê": "e",
        "ô": "o", "Ô": "o",
    }
)

ASCII_FOLD_MAP = str.maketrans(
    {
        "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
        "â": "a", "î": "i", "û": "u", "ê": "e", "ô": "o",
    }
)

STOP_WORDS: frozenset[str] = frozenset(
    {
        "ve", "veya", "ya", "da", "de", "ki", "ile", "için", "gibi", "kadar",
        "göre", "karşı", "sonra", "önce", "beri", "üzere", "üzerine",
        "hakkında", "ilgili", "dair", "olan", "oldu", "olur", "olsun", "olarak",
        "ama", "fakat", "ancak", "lakin", "çünkü", "zira", "hem", "ise", "bile",
        "daha", "çok", "az", "pek", "en", "hiç", "her", "bazı", "birçok",
        "tüm", "bütün", "bir", "bu", "şu", "o", "ben", "sen", "biz", "siz",
        "bana", "sana", "bize", "size", "beni", "seni", "bizi", "sizi",
        "ne", "nasıl", "neden", "niçin", "niye", "nerede", "kim", "kime",
        "kimi", "hangi", "kaç", "acaba", "lütfen", "mi", "mı", "mu", "mü",
        "var", "yok", "değil", "idi", "imiş", "şey", "olmak", "etmek", "yapmak",
    }
)

_SUFFIXES: tuple[str, ...] = (
    "larından", "lerinden", "larını", "lerini", "larına", "lerine",
    "larında", "lerinde", "larının", "lerinin", "lardır", "lerdir",
    "acak", "ecek", "ıyor", "iyor", "uyor", "üyor",
    "ırım", "irim", "urum", "ürüm", "arım", "erim",
    "ması", "mesi", "madan", "meden", "maya", "meye",
    "ları", "leri", "lara", "lere", "ların", "lerin", "lardan", "lerden",
    "lar", "ler", "dan", "den", "tan", "ten", "nda", "nde",
    "lık", "lik", "luk", "lük", "mış", "miş", "muş", "müş",
    "sız", "siz", "suz", "süz", "dır", "dir", "dur", "dür",
    "ım", "im", "um", "üm", "ın", "in", "un", "ün",
    "sı", "si", "su", "sü", "la", "le", "ya", "ye", "da", "de", "ta", "te",
    "ı", "i", "u", "ü", "a", "e",
)


def normalize_tr(text: str) -> str:
    """Lowercase using Turkish rules (İ->i, I->ı) and fold circumflexes."""
    if not text:
        return ""
    s = str(text).translate(CIRCUMFLEX_MAP)
    s = s.replace("İ", "i").replace("I", "ı").lower()
    s = s.replace("\u0307", "")
    s = re.sub(r"['’`´ʻʼ]", "", s)
    s = re.sub(r"[^a-zçğıöşü0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def fold_ascii(text: str) -> str:
    if not text:
        return ""
    return normalize_tr(text).translate(ASCII_FOLD_MAP)


def stem_tr(word: str) -> str:
    """Simple general Turkish inflectional suffix stripper."""
    w = normalize_tr(word)
    if not w or len(w) <= 3:
        return w
    for _ in range(2):
        changed = False
        for suffix in _SUFFIXES:
            if w.endswith(suffix) and len(w) - len(suffix) >= 3:
                w = w[: -len(suffix)]
                if w.endswith("ğ") and len(w) >= 4:
                    w = w[:-1] + "k"
                changed = True
                break
        if not changed:
            break
    return w


_FOLDED_STOP_WORDS: frozenset[str] = frozenset(fold_ascii(w) for w in STOP_WORDS)


def tokenize(text: str) -> list[str]:
    norm = normalize_tr(text)
    if not norm:
        return []
    return [
        w
        for w in norm.split(" ")
        if len(w) >= 2 and w not in STOP_WORDS and fold_ascii(w) not in _FOLDED_STOP_WORDS
    ]
