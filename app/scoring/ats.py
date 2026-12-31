"""The ATS estimate: a formula in plain code, so before and after can be compared fairly.

Must-haves 60, nice-to-haves 20, sections 10, length 5, format 5. It is my own
estimate and not any employer's real score.
"""

import re

from app.guardrails import plain
from app.schemas import JobProfile, Need

HEADINGS = {
    "summary": r"summary|profile|objective|about me",
    "experience": r"experience|employment|work history|career history",
    "education": r"education|qualifications|academic",
    "skills": r"skills|competenc|technologies",
}


def shows(need: Need, text: str) -> bool:
    """True when any of the need's search words stands in the text as a whole word."""
    return any(
        re.search(rf"(?<!\w){re.escape(plain(word))}(?:s|es)?(?!\w)", text)
        for word in need.search_words
    )


def score(job: JobProfile, cv_text: str, *, pages: int, simple_layout: bool, has_contact: bool) -> dict:
    """Score one CV. Repeating a word earns nothing extra."""
    text = plain(cv_text)
    found = {need.name: shows(need, text) for need in job.needs}
    must = [n for n in job.needs if n.must_have]
    nice = [n for n in job.needs if not n.must_have]
    must_points, nice_points = (60, 20) if must and nice else (80, 0) if must else (0, 80)
    lines = [line.strip().casefold() for line in cv_text.splitlines()]
    sections = {
        name: any(len(line) < 45 and re.search(words, line) for line in lines)
        for name, words in HEADINGS.items()
    } | {"contact": has_contact}

    def share(needs: list[Need], points: int) -> float:
        return points * sum(found[n.name] for n in needs) / len(needs) if needs else 0

    parts = {
        "must_haves": round(share(must, must_points)),
        "nice_to_haves": round(share(nice, nice_points)),
        "sections": 2 * sum(sections.values()),
        "length": 5 if pages <= 2 else 0,
        "format": 5 if simple_layout else 0,
    }
    return {
        "total": sum(parts.values()),
        "parts": parts,
        "out_of": {"must_haves": must_points, "nice_to_haves": nice_points,
                   "sections": 10, "length": 5, "format": 5},
        "matched": [name for name, ok in found.items() if ok],
        "missing": [name for name, ok in found.items() if not ok],
    }
