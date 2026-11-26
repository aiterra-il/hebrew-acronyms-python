from __future__ import annotations

import re
from dataclasses import dataclass, replace

from ._data import RAW_ACRONYMS

__version__ = "1.0.0"

__all__ = [
    "ACRONYMS",
    "CATEGORIES",
    "Acronym",
    "FoundAcronym",
    "LookupResult",
    "Meaning",
    "category_label",
    "expand",
    "find_acronyms",
    "lookup",
    "normalize",
    "search",
]

CATEGORIES: dict[str, str] = {
    "army": "צבא וביטחון",
    "torah": "תורה, הלכה וחכמים",
    "law": "משפט וחוק",
    "state": "מדינה, ציבור ותחבורה",
    "business": "עסקים וכסף",
    "general": "כתיבה וכללי",
    "edu": "לימודים ותארים",
    "health": "רפואה ומדע",
    "units": "מידות ומקומות",
}

_SPACE_CHARS = (
    "\t\n\v\f\r   "
    + "".join(chr(code) for code in range(0x2000, 0x200B))
    + "    　﻿"
)
_SPACES = re.compile(f"[{re.escape(_SPACE_CHARS)}]+")
_NIKUD = re.compile("[֑-ׇ]")
_QUOTE_MARKS = re.compile("[\"'`׳״‘’“”]")
_PUNCTUATION = re.compile("[.\\-־_]")
_TOKEN = re.compile("[א-ת\"'׳״’”]+")
_INNER_GERSHAYIM = re.compile("[א-ת][\"״”][א-ת]")
_FINAL_GERESH = re.compile("[א-ת]['׳’]\\Z")
_LEADING_QUOTES = re.compile("[\"'”’]*")
_TRAILING_QUOTES = re.compile("[\"”]*\\Z")
_PREFIX_LETTERS = "ובהלמשכ"
_MAX_PREFIX = 3


@dataclass(frozen=True)
class Meaning:
    text: str
    category: str


@dataclass(frozen=True)
class Acronym:
    acronym: str
    normalized: str
    meanings: tuple[Meaning, ...]


@dataclass(frozen=True)
class LookupResult:
    acronym: str
    normalized: str
    meanings: tuple[Meaning, ...]
    prefix: str


@dataclass(frozen=True)
class FoundAcronym:
    match: str
    index: int
    entry: LookupResult


def _text_of(value: object) -> str:
    return "" if value is None else str(value)


def normalize(value: object) -> str:
    text = _text_of(value)
    for pattern in (_NIKUD, _QUOTE_MARKS, _PUNCTUATION, _SPACES):
        text = pattern.sub("", text)
    return text


def _phrase_of(value: object) -> str:
    text = _QUOTE_MARKS.sub("", _NIKUD.sub("", _text_of(value)))
    return _SPACES.sub(" ", text).strip(_SPACE_CHARS)


ACRONYMS: tuple[Acronym, ...] = tuple(
    Acronym(
        acronym=acronym,
        normalized=normalize(acronym),
        meanings=tuple(Meaning(text=text, category=category) for text, category in meanings),
    )
    for acronym, meanings in RAW_ACRONYMS
)


def _merge_by_spelling(entries: tuple[Acronym, ...]) -> dict[str, Acronym]:
    merged: dict[str, Acronym] = {}
    for entry in entries:
        existing = merged.get(entry.normalized)
        if existing is None:
            merged[entry.normalized] = entry
            continue
        known = {meaning.text for meaning in existing.meanings}
        added = tuple(meaning for meaning in entry.meanings if meaning.text not in known)
        merged[entry.normalized] = replace(existing, meanings=existing.meanings + added)
    return merged


_BY_SPELLING = _merge_by_spelling(ACRONYMS)


def _prefix_splits(spelling: str) -> list[tuple[str, str]]:
    splits = []
    for length in range(1, _MAX_PREFIX + 1):
        if length >= len(spelling) - 1:
            break
        prefix = spelling[:length]
        if all(letter in _PREFIX_LETTERS for letter in prefix):
            splits.append((prefix, spelling[length:]))
    return splits


def _with_prefix(entry: Acronym, prefix: str) -> LookupResult:
    return LookupResult(
        acronym=entry.acronym,
        normalized=entry.normalized,
        meanings=entry.meanings,
        prefix=prefix,
    )


def lookup(word: object) -> LookupResult | None:
    spelling = normalize(word)
    if not spelling:
        return None
    exact = _BY_SPELLING.get(spelling)
    if exact is not None:
        return _with_prefix(exact, "")
    for prefix, rest in _prefix_splits(spelling):
        entry = _BY_SPELLING.get(rest)
        if entry is not None:
            return _with_prefix(entry, prefix)
    return None


def _score_of(entry: Acronym, spelling: str, phrase: str) -> int:
    if entry.normalized == spelling:
        return 0
    if entry.normalized.startswith(spelling):
        return 1
    for meaning in entry.meanings:
        text = _phrase_of(meaning.text)
        if phrase in text or any(word.startswith(phrase) for word in text.split(" ")):
            return 2
    return -1


def _in_category(entry: Acronym, category: str | None) -> Acronym:
    if not category:
        return entry
    kept = tuple(meaning for meaning in entry.meanings if meaning.category == category)
    return replace(entry, meanings=kept)


def search(query: object = "", *, category: str | None = None, limit: int = 20) -> list[Acronym]:
    pool = [_in_category(entry, category) for entry in _BY_SPELLING.values()]
    pool = [entry for entry in pool if entry.meanings]
    spelling = normalize(query)
    if not spelling:
        return pool[:limit]
    phrase = _phrase_of(query)
    scored = [(_score_of(entry, spelling, phrase), entry) for entry in pool]
    ranked = sorted(
        (item for item in scored if item[0] >= 0),
        key=lambda item: (item[0], item[1].normalized),
    )
    return [entry for _, entry in ranked[:limit]]


def _looks_like_acronym(token: str) -> bool:
    return bool(_INNER_GERSHAYIM.search(token) or _FINAL_GERESH.search(token))


def _spoken_form(meaning: Meaning) -> str:
    return meaning.text.split(",")[0].strip(_SPACE_CHARS)


def _spoken_prefix(prefix: str) -> str:
    return prefix[:-1] if prefix.endswith("ה") else prefix


def _split_quotes(token: str) -> tuple[str, str, str]:
    leading = _LEADING_QUOTES.match(token).group(0)
    rest = token[len(leading):]
    trailing = _TRAILING_QUOTES.search(rest).group(0)
    return leading, rest[: len(rest) - len(trailing)], trailing


def expand(text: object, *, ambiguous: str = "keep") -> str:
    def spoken(match: re.Match[str]) -> str:
        token = match.group(0)
        leading, core, trailing = _split_quotes(token)
        if not _looks_like_acronym(core):
            return token
        entry = lookup(core)
        if entry is None:
            return token
        if len(entry.meanings) > 1 and ambiguous != "first":
            return token
        return f"{leading}{_spoken_prefix(entry.prefix)}{_spoken_form(entry.meanings[0])}{trailing}"

    return _TOKEN.sub(spoken, _text_of(text))


def find_acronyms(text: object) -> list[FoundAcronym]:
    found = []
    for match in _TOKEN.finditer(_text_of(text)):
        leading, core, _ = _split_quotes(match.group(0))
        if not _looks_like_acronym(core):
            continue
        entry = lookup(core)
        if entry is not None:
            found.append(FoundAcronym(match=core, index=match.start() + len(leading), entry=entry))
    return found


def category_label(category: str) -> str:
    return CATEGORIES.get(category, "")
