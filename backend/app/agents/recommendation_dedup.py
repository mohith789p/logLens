"""Deterministic deduplication for Resolution Agent short-term and long-term recommendations."""

import re
from typing import Any

PRIORITY_RANK = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}

OP_GROUPS: dict[str, set[str]] = {
    "scale_up": {"increase", "raise", "expand", "grow", "scale", "bump", "higher", "more"},
    "reduce_load": {"reduce", "limit", "throttle", "shed", "cap", "decrease", "lower", "rate"},
    "investigate_fix": {"investigate", "fix", "debug", "resolve", "patch", "repair", "leak", "optimize", "tune"},
    "monitor_alert": {"monitor", "alert", "alerting", "track", "observe", "watch", "metrics"},
    "resilience": {"circuit", "breaker", "retry", "backoff", "fallback"},
    "restart": {"restart", "reboot", "recycle", "flush", "reset"},
}

STOPWORDS = {
    "the", "a", "an", "to", "of", "in", "on", "for", "and", "or", "with", "by", "from", "at",
    "that", "this", "be", "is", "are", "as", "into", "configure", "set", "up", "add", "implement",
    "enable", "manually", "immediately", "temporarily", "permanent", "permanently", "current",
    "existing", "value", "eg", "capacity", "maximum", "max", "alleviate", "accommodate", "prevent",
}
ALL_OP_WORDS = {w for words in OP_GROUPS.values() for w in words}


def _tokens(text: str) -> list[str]:
    cleaned = re.sub(r"\b\d+\b", " ", text.lower())
    return re.findall(r"[a-z]+", cleaned)


def _op_group(tokens: list[str]) -> str | None:
    tok_set = set(tokens)
    for group, words in OP_GROUPS.items():
        if tok_set & words:
            return group
    return None


def _core_tokens(tokens: list[str]) -> set[str]:
    return {t for t in tokens if t not in STOPWORDS and t not in ALL_OP_WORDS and len(t) > 1}


def _is_duplicate(a: dict[str, Any], b: dict[str, Any]) -> bool:
    act_a = " ".join(_tokens(a.get("action", "")))
    act_b = " ".join(_tokens(b.get("action", "")))
    if not act_a or not act_b:
        return False
    if act_a == act_b:
        return True

    toks_a, toks_b = _tokens(a.get("action", "")), _tokens(b.get("action", ""))
    op_a, op_b = _op_group(toks_a), _op_group(toks_b)
    if not op_a or op_a != op_b:
        return False

    core_a, core_b = _core_tokens(toks_a), _core_tokens(toks_b)
    if not core_a or not core_b:
        return False
    inter = core_a & core_b
    union = core_a | core_b
    return len(inter) >= 2 and (len(inter) / len(union)) >= 0.6


def _merge_items(primary: dict[str, Any], dup: dict[str, Any]) -> dict[str, Any]:
    merged = dict(primary)
    if len(dup.get("action", "")) > len(primary.get("action", "")):
        merged["action"] = dup["action"]

    r1, r2 = (primary.get("reason") or "").strip(), (dup.get("reason") or "").strip()
    if r2 and r2 not in r1:
        merged["reason"] = f"{r1} {r2}".strip() if r1 else r2

    p1 = PRIORITY_RANK.get(primary.get("priority", "MEDIUM"), 1)
    p2 = PRIORITY_RANK.get(dup.get("priority", "MEDIUM"), 1)
    merged["priority"] = dup.get("priority", "MEDIUM") if p2 < p1 else primary.get("priority", "MEDIUM")

    prereqs = list(dict.fromkeys([*(primary.get("prerequisites") or []), *(dup.get("prerequisites") or [])]))
    if prereqs or "prerequisites" in primary or "prerequisites" in dup:
        merged["prerequisites"] = prereqs

    ev1 = primary.get("supporting_evidence") or []
    ev2 = dup.get("supporting_evidence") or []
    if ev1 or ev2:
        seen_ev: set[tuple] = set()
        combined_ev = []
        for ev in [*ev1, *ev2]:
            key = (ev.get("source_file"), ev.get("line_number"), ev.get("raw"))
            if key not in seen_ev:
                seen_ev.add(key)
                combined_ev.append(ev)
        merged["supporting_evidence"] = combined_ev

    return merged


def _dedup_list(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in items:
        idx = next((i for i, existing in enumerate(out) if _is_duplicate(existing, item)), None)
        if idx is None:
            out.append(dict(item))
        else:
            out[idx] = _merge_items(out[idx], item)
    return out


def deduplicate_recommendations(resolution_output: dict[str, Any]) -> dict[str, Any]:
    """Deduplicate recommendations within and across short-term and long-term lists."""
    short_list = _dedup_list(resolution_output.get("short_term_actions") or [])
    long_raw = _dedup_list(resolution_output.get("long_term_actions") or [])

    long_list: list[dict[str, Any]] = []
    for item in long_raw:
        match_idx = next((i for i, s in enumerate(short_list) if _is_duplicate(s, item)), None)
        if match_idx is not None:
            short_list[match_idx] = _merge_items(short_list[match_idx], item)
        else:
            long_list.append(item)

    return {
        **resolution_output,
        "short_term_actions": short_list,
        "long_term_actions": long_list,
    }
