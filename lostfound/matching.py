"""Scores how likely a found report and a lost report describe the same item.

The score is a weighted average of independent checks (category, description,
colour, place, time). A check whose input is missing on either side is
*skipped* and its weight is dropped, so missing data never counts as a
mismatch. A found report dated clearly before the loss is capped low.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import vocab

WEIGHTS = {
    "category": 25,
    "description": 35,
    "color": 15,
    "place": 15,
    "time": 10,
}

# Lost times are usually a guess ("sometime this afternoon"), so allow a
# little slack before treating "found before lost" as impossible.
TIME_GRACE = timedelta(hours=2)
IMPOSSIBLE_TIME_CAP = 15


# --------------------------------------------------------------------------
# Text normalisation
# --------------------------------------------------------------------------

_WORD_RE = re.compile(r"[a-z0-9]+|[\uac00-\ud7a3]+")
_HANGUL_RE = re.compile(r"^[\uac00-\ud7a3]+$")


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("es") and word[-3] in "sxz":
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _raw_words(text: str | None) -> list[str]:
    return _WORD_RE.findall((text or "").lower())


def _strip_particle(word: str) -> str:
    for p in vocab.KO_PARTICLES:
        if word.endswith(p) and len(word) - len(p) >= 2:
            return word[: -len(p)]
    return word


def _split_korean(token: str) -> list[str]:
    """Korean is often written without spaces and with particles attached
    ("검은지갑을"). Split a Hangul token into the known vocabulary words it
    contains, longest first, and keep leftovers (minus particles) as words."""
    if token in _KO_TERMS:
        return [token]
    for p in vocab.KO_PARTICLES:  # known word + particle, e.g. "폰을"
        if token.endswith(p) and token[: -len(p)] in _KO_TERMS:
            return [token[: -len(p)]]
    out, rest, i = [], "", 0
    while i < len(token):
        hit = None
        for n in range(min(_KO_MAX, len(token) - i), 1, -1):  # 2+ syllables
            if token[i:i + n] in _KO_TERMS:
                hit = token[i:i + n]
                break
        if hit:
            if rest:
                out.append(rest)
                rest = ""
            out.append(hit)
            i += len(hit)
        else:
            rest += token[i]
            i += 1
    if rest:
        out.append(rest)
    words_ = []
    for w in out:
        if w not in _KO_TERMS:
            w = _strip_particle(w)
            if (len(w) < 2 or w.startswith(vocab.KO_STOP_PREFIXES)
                    or w.endswith(("요", "니다", "어서", "는데"))):  # verb endings
                continue
        words_.append(w)
    return words_


def words(text: str | None) -> list[str]:
    out = []
    for w in _raw_words(text):
        if _HANGUL_RE.match(w):
            out.extend(_split_korean(w))
        else:
            out.append(w)
    return out


def _build_phrase_index(groups: dict[str, list[str]]):
    """phrase tuple -> concept, longest phrases first."""
    index = {}
    for concept, phrases in groups.items():
        for phrase in phrases:
            index[tuple(_stem(w) for w in _raw_words(phrase))] = concept
    max_len = max(len(k) for k in index)
    return index, max_len


# Every Korean word the vocabulary knows; used to split unspaced Korean.
_KO_TERMS = {w for group in (*vocab.SYNONYMS.values(),
                             *(p["aliases"] for p in vocab.PLACES.values()),
                             vocab.KO_COLORS.keys())
             for phrase in group for w in _raw_words(phrase) if _HANGUL_RE.match(w)}
_KO_MAX = max(map(len, _KO_TERMS))

_SYN_INDEX, _SYN_MAX = _build_phrase_index(vocab.SYNONYMS)
_COLOR_INDEX, _COLOR_MAX = _build_phrase_index(vocab.COLOR_FAMILIES)
_PLACE_INDEX, _PLACE_MAX = _build_phrase_index(
    {k: v["aliases"] for k, v in vocab.PLACES.items()}
)
_STOP = {_stem(w) for w in vocab.STOPWORDS}


def _greedy_phrases(tokens, index, max_len):
    """Yield (concept or None, token span) using longest-match-first."""
    i = 0
    while i < len(tokens):
        for n in range(min(max_len, len(tokens) - i), 0, -1):
            key = tuple(tokens[i:i + n])
            if key in index:
                yield index[key], key
                i += n
                break
        else:
            yield None, (tokens[i],)
            i += 1


def concepts(text: str | None) -> Counter:
    """Bag of normalised terms: synonyms collapse to one concept id, other
    words are kept (stemmed) so specific details like 'hello kitty' still
    count. Colour words are removed (they are scored separately)."""
    tokens = [_stem(w) for w in words(text)]
    bag = Counter()
    for concept, span in _greedy_phrases(tokens, _SYN_INDEX, _SYN_MAX):
        if concept:
            bag["#" + concept] += 1
        else:
            w = span[0]
            if w in _STOP or len(w) < 2:
                continue
            if (w,) in _COLOR_INDEX or w in vocab.KO_COLORS:
                continue
            bag[w] += 1
    return bag


def _color_tokens(text):
    tokens = []
    for w in words(text):
        tokens.extend(_raw_words(vocab.KO_COLORS.get(w, w)))
    return [_stem(w) for w in tokens]


def extract_colors(text: str | None) -> set[str]:
    """Return a set of (family, exact-word) pairs encoded as 'family:word'."""
    tokens = _color_tokens(text)
    found = set()
    for family, span in _greedy_phrases(tokens, _COLOR_INDEX, _COLOR_MAX):
        if family:
            found.add(f"{family}:{' '.join(span)}")
    return found


def resolve_place(text: str | None) -> str | None:
    tokens = [_stem(w) for w in words(text)]
    for place, _ in _greedy_phrases(tokens, _PLACE_INDEX, _PLACE_MAX):
        if place:
            return place
    return None


def _trigrams(text: str) -> Counter:
    s = " " + " ".join(words(text)) + " "
    return Counter(s[i:i + 3] for i in range(len(s) - 2))


def _cosine(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    dot = sum(a[k] * b[k] for k in a.keys() & b.keys())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb)


# --------------------------------------------------------------------------
# Individual checks. Each returns (score in [0,1] or None if skipped, reason)
# --------------------------------------------------------------------------

def check_category(lost, found):
    a, b = lost.get("category"), found.get("category")
    if not a or not b or a == "other" or b == "other":
        return None, None
    label = vocab.CATEGORY_LABELS.get(a, a)
    if a == b:
        return 1.0, f"same category ({label})"
    rel = vocab.RELATED_CATEGORIES.get(frozenset({a, b}), 0.0)
    if rel:
        return rel, "related category"
    return 0.0, "different category"


def check_description(lost, found):
    ta, tb = lost.get("description"), found.get("description")
    if not (ta or "").strip() or not (tb or "").strip():
        return None, None
    ca, cb = concepts(ta), concepts(tb)
    shared = ca.keys() & cb.keys()
    if ca and cb:
        # Dice coefficient on the concept sets; concepts (synonym groups)
        # count double because they describe what the item *is*.
        def weight(k):
            return 2.0 if k.startswith("#") else 1.0
        inter = sum(weight(k) for k in shared)
        total = sum(weight(k) for k in ca) + sum(weight(k) for k in cb)
        concept_sim = 2 * inter / total if total else 0.0
    else:
        concept_sim = 0.0
    char_sim = _cosine(_trigrams(ta), _trigrams(tb))
    score = min(1.0, 0.75 * concept_sim + 0.25 * char_sim)
    # Favour showing the synonym hits ("wallet ≈ card holder") in the reason.
    if shared:
        terms = sorted(shared, key=lambda k: (not k.startswith("#"), k))[:3]
        pretty = ", ".join(t.lstrip("#") for t in terms)
        return score, f"similar description ({pretty})"
    if score >= 0.3:
        return score, "similar wording"
    return score, None


def check_color(lost, found):
    a = extract_colors(lost.get("color"))
    b = extract_colors(found.get("color"))
    if not a or not b:
        return None, None
    words_a = {c.split(":", 1)[1] for c in a}
    words_b = {c.split(":", 1)[1] for c in b}
    fam_a = {c.split(":", 1)[0] for c in a}
    fam_b = {c.split(":", 1)[0] for c in b}
    if words_a & words_b:
        return 1.0, f"same color ({sorted(words_a & words_b)[0]})"
    if fam_a & fam_b:
        return 0.7, (f"similar color ({sorted(words_a)[0]} ≈ "
                     f"{sorted(words_b)[0]})")
    dark_a = "dark" in words_a or "black" in fam_a
    dark_b = "dark" in words_b or "black" in fam_b
    if (dark_a and fam_b & vocab.DARK_TONES) or (dark_b and fam_a & vocab.DARK_TONES):
        return 0.4, "both dark colors"
    return 0.0, "different color"


def check_place(lost, found):
    pa, pb = resolve_place(lost.get("place")), resolve_place(found.get("place"))
    if not pa or not pb:
        # Fall back to raw text equality when the place is not in the table.
        ra = " ".join(words(lost.get("place")))
        rb = " ".join(words(found.get("place")))
        if ra and rb:
            if ra == rb:
                return 1.0, f"found at the same place ({found.get('place')})"
            return None, None  # unknown places: can't judge, so skip
        return None, None
    name = found.get("place")
    if pa == pb:
        return 1.0, f"found near {name}"
    if vocab.PLACES[pa]["zone"] == vocab.PLACES[pb]["zone"]:
        return 0.6, f"found nearby ({name}, same area of campus)"
    return 0.1, "found in a different part of campus"


def _parse_time(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def _human_delta(delta: timedelta) -> str:
    hours = delta.total_seconds() / 3600
    if hours < 1:
        return "within an hour"
    if hours < 48:
        return f"{round(hours)} h"
    return f"{round(hours / 24)} days"


def check_time(lost, found):
    """Returns (score, reason, impossible_flag)."""
    tl, tf = _parse_time(lost.get("event_time")), _parse_time(found.get("event_time"))
    if not tl or not tf:
        return None, None, False
    delta = tf - tl
    if delta < -TIME_GRACE:
        return 0.0, "found before it was reported lost", True
    days = max(delta.total_seconds(), 0) / 86400
    # 1.0 for same day, ~0.5 after a week, floor 0.1.
    score = max(0.1, math.exp(-days / 10))
    if delta.total_seconds() <= 0:
        return score, "found around the time it was lost", False
    return score, f"found {_human_delta(delta)} after the loss", False


# --------------------------------------------------------------------------
# Combined score
# --------------------------------------------------------------------------

@dataclass
class Match:
    score: int
    reasons: list[str]
    parts: dict = field(default_factory=dict)  # check -> score or None
    found_before_lost: bool = False


def score_pair(lost: dict, found: dict, weights: dict | None = None) -> Match:
    weights = weights or WEIGHTS
    parts, reasons = {}, []
    checks = {
        "category": check_category,
        "description": check_description,
        "color": check_color,
        "place": check_place,
    }
    for name, fn in checks.items():
        if weights.get(name):
            parts[name], reason = fn(lost, found)
            if reason:
                reasons.append((parts[name], reason))
    impossible = False
    if weights.get("time"):
        parts["time"], reason, impossible = check_time(lost, found)
        if reason:
            reasons.append((parts["time"], reason))

    used = {k: v for k, v in parts.items() if v is not None}
    total_w = sum(weights[k] for k in used)
    if total_w == 0:
        return Match(0, ["not enough information to compare"], parts)
    raw = sum(weights[k] * v for k, v in used.items()) / total_w
    # Fewer checks = less evidence. Shrink the score a little toward 0 when
    # most of the information is missing so a lone category match can't
    # reach 100.
    coverage = total_w / sum(weights.values())
    score = 100 * raw * (0.6 + 0.4 * coverage)
    if impossible:
        score = min(score, IMPOSSIBLE_TIME_CAP)

    # Positive reasons first (strongest first), then negatives.
    reasons.sort(key=lambda r: -r[0])
    ordered = [r for s, r in reasons if s >= 0.5] + [r for s, r in reasons if s < 0.5]
    skipped = [k for k, v in parts.items() if v is None]
    if skipped:
        ordered.append("not compared: " + ", ".join(skipped))
    return Match(round(score), ordered, parts, impossible)


def rank(lost: dict, candidates: list[dict], weights: dict | None = None,
         min_score: int = 0):
    """Return [(found_report, Match)] sorted best first."""
    results = [(c, score_pair(lost, c, weights)) for c in candidates]
    results = [r for r in results if r[1].score >= min_score]
    results.sort(key=lambda r: (-r[1].score, str(r[0].get("id", ""))))
    return results
