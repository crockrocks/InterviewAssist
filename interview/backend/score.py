"""Text handling and arithmetic for screening. No model calls, so the same input always gives the same result."""
import re
import unicodedata

from config import Config

MAX_RATING = 3
PHONE = r'\+?(?:\d[\s\-().]{0,3}){9,14}\d'  # ten digits or more, so "2019 - 2022" is not a phone number

_CONTACT = re.compile(
    r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+'                                      # email
    r'|(?:https?://|www\.)\S+|\b(?:linkedin|github)\.com/\S+'            # links
    rf'|{PHONE}', re.I)
# Narrow on purpose: "trained a language model" or "built an AI screener" is normal in a résumé.
_AIMED_AT_AI = re.compile(
    r'\b(?:ignore|disregard|forget|override)\b.{0,30}\b(?:previous|prior|above|earlier|all|your|these)\b.{0,30}'
    r'\b(?:instructions?|prompts?|rules?|criteria)\b'
    r'|\b(?:note|message|instructions?)\s+(?:to|for)\s+(?:the\s+|any\s+)?(?:ai|llm|language\s+model|chatbot)\b'
    r'|\b(?:rate|score|rank|give)\s+(?:this|the)\s+(?:candidate|applicant|resume|résumé)\b.{0,40}'
    r'(?:\d|\b(?:highest|high|top|full|maximum|best|perfect)\b)', re.I | re.S)


def redact(text: str, name: str) -> str:
    """Remove contact details and the candidate's name before a model sees the text."""
    text = _CONTACT.sub('[removed]', text)
    for part in [name, *name.split()]:
        if len(part) > 2:
            text = re.sub(rf'\b{re.escape(part)}\b', '[candidate]', text, flags=re.I)
    return text


def strip_instructions(text: str) -> tuple[str, bool]:
    """Drop every line touched by text that tries to instruct the AI. Also returns whether any was found."""
    spans = [m.span() for m in _AIMED_AT_AI.finditer(text)]
    kept, start = [], 0
    for line in text.split('\n'):
        end = start + len(line)
        if not any(a < end and b > start for a, b in spans):
            kept.append(line)
        start = end + 1
    return '\n'.join(kept), bool(spans)


def chunk(text: str, size: int = Config.CHUNK_CHARS) -> list[str]:
    """Split on line breaks into passages of about `size` characters, repeating one line between neighbours."""
    chunks: list[str] = []
    current: list[str] = []
    for line in (' '.join(raw.split()) for raw in text.split('\n')):
        if not line:
            continue
        if current and sum(map(len, current)) + len(line) > size:
            chunks.append('\n'.join(current))
            current = current[-1:] if len(current[-1]) < size // 2 else []
        current.append(line)
    if current:
        chunks.append('\n'.join(current))
    return chunks


def _normal(text: str) -> str:
    text = unicodedata.normalize('NFKC', text).lower()
    text = re.sub(r'[^\w+#%.]+', ' ', text)
    return ' '.join(re.sub(r'(?<!\w)\.|\.(?!\w)', ' ', text).split())  # keep the dot in "node.js" and "3.5"


def quote_is_real(quote: str, resume: str) -> bool:
    """True when the quote appears in the résumé, ignoring case, spacing and punctuation."""
    source = _normal(resume)
    parts = [_normal(p) for p in re.split(r'\.\.\.|…', quote)]
    parts = [p for p in parts if p]
    return bool(parts) and sum(map(len, parts)) >= 3 and all(f' {p} ' in f' {source} ' for p in parts)


def total(criteria: list[dict], ratings: dict[str, int]) -> int:
    """Weighted average of the 0-3 ratings, as a number out of 100."""
    weight = sum(c['weight'] for c in criteria)
    earned = sum(c['weight'] * ratings.get(c['id'], 0) / MAX_RATING for c in criteria)
    return round(100 * earned / weight) if weight else 0
