"""Agent 2. Collects facts: from the CV first, then by asking one question at a time.

It has one job and three moments: read a CV, compare it with the job, read an answer.
"""

from datetime import date

from app.facts import in_words
from app.guardrails import UNFAIR_WORDS, leaks_secret, plain
from app.llm import ModelClient, Reply, as_material
from app.schemas import AnswerReading, Fact, GapReading, JobProfile, Match, ReadFacts, Topic

NAME = "interviewer"


def need_lines(matches: list[Match]) -> str:
    """The needs, one on each line, with their IDs."""
    return "\n".join(
        f"{m.id} {m.need} ({'must' if m.must_have else 'nice'}, {m.status})" for m in matches
    )


def fact_lines(facts: list[Fact]) -> str:
    """The facts, one on each line, with their IDs. Personal details are never sent."""
    lines = [
        f"{f.id} ({f.kind}{', under ' + f.under if f.under else ''}) {in_words(f)}"
        for f in facts
        if f.kind != "personal"
    ]
    return "\n".join(lines) or "none yet"


def today() -> str:
    """The month, so that a degree from this year is not taken for a plan."""
    return f"TODAY: {date.today():%B %Y}. A date before today is in the past."


def topic_line(topic: Topic | None) -> str:
    """One topic with its ID, or the word none."""
    return f"{topic.id} {topic.about}" if topic else "none"


async def read_cv(model: ModelClient, cv_text: str) -> Reply[ReadFacts]:
    """List the facts in a CV, each with the words that prove it."""
    return await model.ask(
        NAME, "interviewer_read_cv.v2", as_material("CV_TEXT", cv_text), ReadFacts,
        temperature=0.0, max_tokens=8000,
    )


async def compare(
    model: ModelClient, matches: list[Match], facts: list[Fact], job: JobProfile
) -> Reply[GapReading]:
    """Say which needs are matched, transferable or missing."""
    material = as_material(
        "MATERIAL",
        f"ROLE: {job.role}\nNEEDS:\n{need_lines(matches)}\nFACTS:\n{fact_lines(facts)}\n"
        "FIRST_TOPIC: none",
    )
    return await model.ask(NAME, "interviewer_compare.v1", material, GapReading, temperature=0.0)


async def read_answer(
    model: ModelClient, *, role: str, matches: list[Match], facts: list[Fact], topic: Topic,
    open_topics: list[Topic], question: str, answer: str, follow_up_allowed: bool,
    earlier_questions: list[str],
) -> Reply[AnswerReading]:
    """Turn one answer into facts and write the next question."""
    material = (
        as_material(
            "MATERIAL",
            f"ROLE: {role}\nNEEDS:\n{need_lines(matches)}\nFACTS:\n{fact_lines(facts)}\n"
            f"CURRENT_TOPIC: {topic_line(topic)}\nQUESTION: {question}\n"
            f"FOLLOW_UP_ALLOWED: {'yes' if follow_up_allowed else 'no'}\n"
            "OPEN_TOPICS:\n" + ("\n".join(map(topic_line, open_topics)) or "none") + "\n"
            "EARLIER_QUESTIONS:\n" + ("\n".join(earlier_questions) or "none"),
        )
        + "\n"
        + as_material("ANSWER", answer)
    )
    return await model.ask(NAME, "interviewer_answer.v2", material, AnswerReading, temperature=0.2)


def usable(question: str, earlier: list[str]) -> bool:
    """A question may be shown only if it is new, short, and free of secrets and unfair topics."""
    return (
        5 < len(question) < 400
        and plain(question) not in {plain(q) for q in earlier}
        and not leaks_secret(question)
        and not UNFAIR_WORDS.search(question)
    )
