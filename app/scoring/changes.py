"""Path B: what changed between the old CV and the new one, and why."""

from app.guardrails import plain
from app.schemas import Claim, Fact, Match


def change_log(draft: list[Claim], facts: list[Fact], matches: list[Match]) -> list[dict]:
    """Compare every new line with the old facts it came from."""
    by_id = {f.id: f for f in facts}
    needs = {m.id: m.need for m in matches}
    rows: list[dict] = []
    used: set[str] = set()
    for claim in draft:
        used |= set(claim.fact_ids)
        if claim.section == "skills":
            continue
        old = [by_id[i] for i in claim.fact_ids if by_id[i].source == "cv"]
        why = f"The job asks for: {needs[claim.serves]}." if claim.serves in needs else ""
        if not old:
            answer = by_id[claim.fact_ids[0]]
            rows.append(_row("Added", "Not there", claim.text, f"{why} Source: {answer.where}.".strip()))
        elif claim.section == "summary":
            rows.append(_row("Summary", " / ".join(f.quote for f in old), claim.text,
                             why or "A short start, made for this job from the same facts."))
        elif all(plain(claim.text).strip(" .") != plain(f.text).strip(" .") for f in old):
            rows.append(_row("Reworded", " / ".join(f.text for f in old), claim.text,
                             why or "Same facts, clearer wording."))
    rows += _moved(draft, facts, needs)
    for fact in facts:
        if fact.source != "cv" or fact.id in used or fact.kind in ("job", "education", "certificate"):
            continue
        reason = (
            "Personal details do not belong in a CV unless you ask for them."
            if fact.kind == "personal"
            else "It does not help with this job. It is still in your profile."
        )
        rows.append(_row("Left out", fact.text, "Not there", reason))
    return rows


def _moved(draft: list[Claim], facts: list[Fact], needs: dict[str, str]) -> list[dict]:
    """The first line under a job, when it was not the first one in the old CV."""
    rows = []
    for job in (f for f in facts if f.kind == "job" and f.source == "cv"):
        old = [f.id for f in facts if f.under == job.id and f.source == "cv"]
        new = next((c for c in draft if c.section == "experience" and c.under == job.id), None)
        place = next((old.index(i) for i in new.fact_ids if i in old), 0) if new else 0
        if new and place > 0:
            why = f"It is the closest match to: {needs[new.serves]}." if new.serves in needs else (
                "It matters most for this job.")
            rows.append(_row("Moved", f"Line {place + 1} under {job.text}", "First line of that job", why))
    return rows


def _row(kind: str, old: str, new: str, why: str) -> dict:
    return {"type": kind, "old": old, "new": new, "why": why}
