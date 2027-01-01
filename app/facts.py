"""Turns what the Interviewer read into numbered facts, and drops what it cannot prove."""

import re

from app.guardrails import is_quoted_from, names_in, numbers_in, plain
from app.schemas import Fact, ReadFacts, ReadJob

# Words that may mean the job is over, so the app adds no `Present`: these in the same sentence, or `LEFT` anywhere.
PAST = re.compile(r"\b(?:was|were|had|did|before|former\w*|previous\w*|ex)\b|(?<!have )(?<!'ve )\bworked\b")
LEFT = re.compile(r"\b(?:left|leaving|resigned|quit|retired|fired|laid off|ended|finished|stopped|closed|moved"
                  r"|until|till|no longer|not|never)\b|n't\b")


def in_words(fact: Fact) -> str:
    """The fact as an agent sees it. A degree told in an answer keeps the person's words, such as "I finished"."""
    if fact.kind in ("education", "certificate") and fact.source == "answer" and plain(fact.quote) != plain(fact.text):
        return f'{fact.text} (their words: "{fact.quote}")'
    return fact.text


def next_id(facts: list[Fact]) -> int:
    """The number after the highest one in use."""
    return max((int(f.id[1:]) for f in facts), default=0) + 1


def keep_proven(
    found: ReadFacts, source_text: str, source: str, where: str, known: list[Fact], asked: str = ""
) -> tuple[list[Fact], dict[str, list[str]], list[str]]:
    """Number each fact whose quote really stands in the source.

    If the model gave no quote, the copied names must stand in the source instead.
    Returns the new facts, the needs each one serves, and a short reason for each one dropped.
    `asked` is the question: "Yes" may confirm a name that the question used.
    """
    facts: list[Fact] = []
    needs: dict[str, list[str]] = {}
    dropped: list[str] = []
    number = next_id(known)
    known_ids = {f.id for f in known}
    already = {plain(f.text) for f in known}

    def add(kind, text, quote, *, fixed=None, under="", serves=(), contradicts="") -> str:
        nonlocal number
        fixed = {k: v.strip() for k, v in (fixed or {}).items() if v and v.strip()}
        quote = quote.strip() or max(fixed.values(), key=len, default=text)  # still checked word for word below
        if kind == "skill" and source == "cv" and re.search(rf"(?<!\w){re.escape(plain(text))}(?!\w)", plain(source_text)):
            quote = text  # a skill in a list is its own proof. The AI often puts a colon after the heading
        problem = _problem(text, quote, fixed, source_text, asked)
        if problem or plain(text) in already:
            if problem:
                dropped.append(problem)
            return ""
        fact = Fact(
            id=f"F{number}", kind=kind, text=text.strip(), fixed=fixed, under=under, source=source,
            where=where, quote=quote.strip(), confirmed=kind != "personal",
            contradicts=contradicts if contradicts in known_ids else "",
        )
        number += 1
        facts.append(fact)
        already.add(plain(text))
        needs[fact.id] = list(serves)
        return fact.id

    for job in found.jobs:
        fixed = {"title": job.title, "employer": job.employer, "start": job.start, "end": job.end}
        line = ", ".join(v for v in (job.title, job.employer) if v) or job.quote
        dates = " to ".join(v for v in (job.start, job.end) if v)
        job_id = add("job", f"{line} ({dates})" if dates else line, job.quote,
                     fixed=fixed, contradicts=job.contradicts)
        if job_id and _still_there(job, source_text):
            facts[-1].fixed["end"] = "Present"
            facts[-1].text = f"{line} ({job.start.strip()} to Present)"
        for duty in job.duties:
            add("duty", duty.text, duty.quote, under=job_id, serves=duty.needs,
                contradicts=duty.contradicts)
    for item in found.education:
        fixed = {"name": item.name, "place": item.place, "date": item.date}
        add(item.kind, ", ".join(v for v in fixed.values() if v), item.quote,
            fixed=fixed, serves=item.needs)
    jobs = {f.id for f in [*known, *facts] if f.kind == "job"}
    for item in found.others:
        add(item.kind, item.text, item.quote, under=item.under if item.under in jobs else "",
            serves=item.needs, contradicts=item.contradicts)
    return facts, needs, dropped


def _still_there(job: ReadJob, source: str) -> bool:
    """True when a sentence ends with `at Example Mills since 2021` and no word says that the job is over.

    In doubt the end stays empty, and the person can type it at the review.
    """
    if not job.start.strip() or job.end.strip() or LEFT.search(plain(source)):
        return False
    told = [plain(s).strip(" .!,;()") for s in re.split(r"(?<=[.!?])\s+|\n", source)]
    return any(s.endswith(f"since {plain(job.start)}") and plain(job.employer or job.title) in s
               and not PAST.search(s) for s in told)


def _problem(text: str, quote: str, fixed: dict[str, str], source: str, asked: str) -> str:
    """Why this fact cannot be kept, or an empty string."""
    if not is_quoted_from(quote, source):
        return "The quote is not in the source"
    for name, value in fixed.items():
        if not is_quoted_from(value, source):
            return f"The {name} is not word for word in the source"
    everything = plain(f"{source} {asked}")
    if numbers_in(text) - numbers_in(everything):
        return "It holds a number that is not in the source"
    if any(name not in everything for name in names_in(text)):
        return "It holds a name that is not in the source"
    return ""
