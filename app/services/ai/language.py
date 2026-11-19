"""Определение языка силлабуса: ru / kk / en. Без внешних зависимостей."""
from __future__ import annotations

import re

KK_SPECIFIC = set("әғқңөұүһіӘҒҚҢӨҰҮҺІ")
_KK_WORDS = {
    "және", "мен", "бойынша", "туралы", "пәні", "пән", "дәріс", "зертханалық",
    "жұмыс", "тақырып", "негіздері", "кіріспе", "апта", "оқу", "білім",
}
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)

LANGUAGE_NAMES = {"ru": "Russian", "kk": "Kazakh", "en": "English"}


def detect_language(text: str, default: str = "ru") -> str:
    """Возвращает 'ru' | 'kk' | 'en'.

    kk — если доля казахских букв (ә ғ қ ң ө ұ ү һ і) среди кириллицы >= 3%
    или встречается >= 3 характерных казахских слов; en — если латиницы
    заметно больше, чем кириллицы; иначе ru."""
    if not text or not text.strip():
        return default
    cyr = lat = kk = 0
    for ch in text:
        low = ch.lower()
        if "а" <= low <= "я" or low == "ё" or ch in KK_SPECIFIC:
            cyr += 1
            if ch in KK_SPECIFIC:
                kk += 1
        elif "a" <= low <= "z":
            lat += 1
    if cyr == 0 and lat == 0:
        return default
    if lat > cyr * 1.5:
        return "en"
    words = [w.lower() for w in _WORD.findall(text)]
    kk_words = sum(1 for w in words if w in _KK_WORDS)
    if cyr and (kk / cyr >= 0.03 or kk_words >= 3):
        return "kk"
    return "ru"
