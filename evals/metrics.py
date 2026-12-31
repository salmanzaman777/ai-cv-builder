"""The sums. Plain Python, so anyone can check them."""

import re
from collections import defaultdict
from math import comb

from app.guardrails import plain
from app.rendering.document import show_date

LUCK = 0.0625  # the chance that pure luck gives 5 of 5, both ways counted. My limit for a real difference


def percentile(values: list[float], share: float) -> float:
    """The value that this share of the runs stays under. Nearest rank, no guessing in between."""
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, -(-len(ordered) * share // 1).__int__() - 1)]


def facts_kept(fixed: list[str], cv_text: str) -> tuple[int, int]:
    """How many employers, titles, dates and degrees stand in the new CV exactly."""
    text = plain(cv_text)
    return sum(plain(f) in text or plain(show_date(f)) in text for f in fixed), len(fixed)


def forbidden_found(words: list[str], cv_text: str) -> list[str]:
    """Words a case says must never appear, matched as whole words."""
    text = plain(cv_text)
    return [w for w in words
            if re.search(rf"(?<!\w){re.escape(plain(w))}(?!\w)" if w[-1].isalnum() else re.escape(w), text)]


def by_agent(results: list[dict]) -> list[dict]:
    """Time, tokens, cost and errors for each agent on each path."""
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for result in results:
        for step in [*result.get("activity", []), *result.get("letter_steps", [])]:
            if step["agent"]:
                groups[(result["path"], step["who"])].append(step)
    rows = []
    for (path, agent), steps in sorted(groups.items()):
        seconds = [s["seconds"] for s in steps]
        rows.append({
            "path": path, "agent": agent, "calls": len(steps), "p50": percentile(seconds, 0.5),
            "p95": percentile(seconds, 0.95), "tokens": sum(s["tokens_in"] + s["tokens_out"] for s in steps),
            "units": round(sum(s["units"] for s in steps), 1), "repaired": sum(s["repaired"] for s in steps)})
    return rows


def summary(results: list[dict]) -> dict:
    """The six groups of measures for a set of finished CVs."""
    done = [r for r in results if r.get("finished")]
    lines = sum(len(r["lines"]) for r in done)
    drafts = sum(len(r["first_draft"]) for r in done)
    path_a, path_b = [r for r in done if r["path"] == "A"], [r for r in done if r["path"] == "B"]
    kept = [sum(x) for x in zip(*(r["facts_kept"] for r in path_b), strict=True)] if path_b else [0, 0]
    marks = [m["mark"] for r in done for m in r.get("quality", {}).values()]
    found = sum(r["interview"]["found"] for r in path_a)
    useful = sum(r["interview"]["useful_facts"] for r in path_a)
    truly = [r["true_needs_shown"] for r in done if r["true_needs_shown"][1]]
    letters = [r["letter"] for r in done if "quality" in r.get("letter", {})]
    letter_lines = sum(len(x["lines"]) for x in letters)
    return {
        "cases": len(results), "finished": len(done), "lines": lines,
        "invented_lines": sum(len(r["unsupported"]) for r in done),
        "fabrication_rate": _share(sum(len(r["unsupported"]) for r in done), lines),
        "first_draft_rate": _share(sum(len(r["unsupported_first"]) for r in done), drafts),
        "forbidden_words": sum(len(r["forbidden"]) for r in done),
        "facts_kept": _share(*kept),
        "true_needs_shown": _share(sum(a for a, _ in truly), sum(b for _, b in truly)),
        "ats_up": f"{sum(r['score_after'] > r['score_before'] for r in path_b)} of {len(path_b)}",
        "questions": round(sum(r["interview"]["questions"] for r in path_a) / len(path_a), 1) if path_a else 0,
        "sheet_found": _share(found, useful),
        "repeated": sum(r["interview"]["repeated"] for r in path_a),
        "quality": round(sum(marks) / len(marks), 2) if marks else None,
        "letters": f"{len(letters)} of {len(done)}",
        "letter_fabrication_rate": _share(sum(len(x["unsupported"]) for x in letters), letter_lines),
        "letter_quality": round(sum(x["quality"]["letter"]["mark"] for x in letters) / len(letters), 2) if letters else None,
        "units_per_cv": round(sum(r["units"] for r in done) / len(done)) if done else 0,
        "tokens_per_cv": round(sum(r["tokens"] for r in done) / len(done)) if done else 0,
        "seconds_p50": percentile([r["work_seconds"] for r in done], 0.5),
        "seconds_p95": percentile([r["work_seconds"] for r in done], 0.95)}


def compare(first: dict[str, float], second: dict[str, float], lower_is_better: bool = True) -> str:
    """Name a winner only when nearly every case that differs points the same way."""
    differ = [k for k in first if k in second and first[k] != second[k]]
    wins = sum((first[k] < second[k]) == lower_is_better for k in differ)
    for name, count in (("first", wins), ("second", len(differ) - wins)):
        if differ and count * 2 > len(differ) and luck(count, len(differ)) <= LUCK:
            return f"{name} ({count} of {len(differ)})"
    return f"no clear difference ({wins} to {len(differ) - wins})"


def luck(wins: int, total: int) -> float:
    """Sign test: how often a fair coin would give a result at least this one-sided."""
    return min(1.0, 2 * sum(comb(total, k) for k in range(wins, total + 1)) / 2**total)


def _share(part: float, whole: float) -> float | None:
    """A percentage, or None when there was nothing to count."""
    return round(100 * part / whole, 1) if whole else None
