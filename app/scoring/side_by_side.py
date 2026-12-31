"""Path B: the old CV and the new one next to each other, with the changed words marked."""

import re
from difflib import SequenceMatcher

from app.guardrails import plain
from app.schemas import Claim, Fact, Match

SECTIONS = {"summary": "Summary", "experience": "Experience", "projects": "Projects", "skills": "Skills"}


def side_by_side(draft: list[Claim], facts: list[Fact], matches: list[Match]) -> list[dict]:
    """One row for each new line, with the old words it came from. Left-out lines stand at the end."""
    by_id = {f.id: f for f in facts}
    needs = {m.id: m.need for m in matches}
    jobs = [f.id for f in facts if f.kind == "job"]
    order = {name: place for place, name in enumerate(SECTIONS)}
    rows, used = [], set()
    for claim in sorted(draft, key=lambda c: (order[c.section], jobs.index(c.under) if c.under in jobs else 0)):
        used |= set(claim.fact_ids)
        old_facts = [by_id[i] for i in claim.fact_ids if by_id[i].source == "cv"]
        old = " / ".join(dict.fromkeys(f.text if claim.section == "skills" else f.quote for f in old_facts))
        kind = "added" if not old else "same" if _key(old) == _key(claim.text) else "changed"
        left, right = mark_words(old, claim.text) if kind == "changed" else (_all(old, "same"), _all(claim.text, "added" if not old else "same"))
        under = by_id[claim.under].text if claim.section == "experience" and claim.under in by_id else ""
        source = "" if old else by_id[claim.fact_ids[0]].where
        rows.append({"section": SECTIONS[claim.section], "under": under, "kind": kind, "old": left, "new": right,
                     "why": f"The job asks for: {needs[claim.serves]}." if claim.serves in needs else "", "source": source})
    for fact in facts:
        if fact.source == "cv" and fact.id not in used and fact.kind not in ("job", "education", "certificate", "language"):
            rows.append({"section": "Left out", "under": "", "kind": "removed", "old": _all(fact.quote, "removed"), "new": [],
                         "why": "It does not help with this job." if fact.kind != "personal" else "Personal details do not belong in a CV.",
                         "source": ""})
    return rows


def mark_words(old: str, new: str) -> tuple[list[dict], list[dict]]:
    """Split both texts into parts that are the same, removed or added, word by word."""
    a, b = old.split(), new.split()
    left, right = [], []
    for step, a1, a2, b1, b2 in SequenceMatcher(None, [_key(w) for w in a], [_key(w) for w in b], autojunk=False).get_opcodes():
        if a2 > a1:
            left.append({"text": " ".join(a[a1:a2]), "mark": "same" if step == "equal" else "removed"})
        if b2 > b1:
            right.append({"text": " ".join(b[b1:b2]), "mark": "same" if step == "equal" else "added"})
    return left, right


def _all(text: str, mark: str) -> list[dict]:
    return [{"text": text, "mark": mark}] if text else []


def _key(text: str) -> str:
    """Compare words without case and without the full stop or comma next to them."""
    return re.sub(r"(?<!\w)[^\w%+#]+|[^\w%+#]+(?!\w)", " ", plain(text)).strip()
