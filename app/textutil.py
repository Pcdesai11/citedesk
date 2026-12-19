from __future__ import annotations

import re
import unicodedata

TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)?")
SPACE_RE = re.compile(r"\s+")
PUNCT_RE = re.compile(r"[^\w\s%-]", re.UNICODE)


STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "do", "does", "did",
    "of", "to", "for", "in", "on", "at", "by", "and", "or", "what", "when",
    "where", "who", "how", "many", "much", "with", "from", "that", "this",
}


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def stem(token: str) -> str:
    for suffix in ("ment", "ing", "ed", "es", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def content_tokens(text: str) -> set[str]:
    return {tok for tok in tokenize(text) if tok not in STOPWORDS}


def bm25_tokens(text: str) -> list[str]:
    tokens = content_tokens(text)
    expanded = set(tokens)
    for tok in tokens:
        if len(tok) >= 8:
            expanded.add(tok[:6])
        expanded.add(stem(tok))
    return sorted(expanded)


def soft_overlap(query: str, sentence: str) -> int:
    q = {stem(tok) for tok in content_tokens(query)}
    if "pto" in content_tokens(query):
        q.update({"paid", "vacation"})
    s = {stem(tok) for tok in content_tokens(sentence)}
    if "paid" in content_tokens(sentence) and "off" in tokenize(sentence):
        s.add("pto")
    hits = 0
    for qt in q:
        if qt in s or any(
            (len(qt) >= 5 and len(st) >= 5 and (st.startswith(qt) or qt.startswith(st)))
            for st in s
        ):
            hits += 1
    return hits


def normalize_for_match(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = PUNCT_RE.sub(" ", text)
    return SPACE_RE.sub(" ", text).strip()


def sentence_split(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]
