"""The plan of the interview, in plain code: what to ask about, in which order, and when to stop."""

from app import config
from app.schemas import JobProfile, Match, Topic

MOST_NEEDS = 5  # must-haves that path A asks about
UNPAID = "Part-time, unpaid or volunteer work: where, when and what they did"  # only for people with no job


def first_matches(job: JobProfile) -> list[Match]:
    """One row for each need, before anything is known about the person."""
    return [
        Match(id=f"N{n}", need=need.name, must_have=need.must_have, status="missing",
              worth_asking=need.must_have, reason="Not asked yet.")
        for n, need in enumerate(job.needs, 1)
    ]


def topics_for_new_cv(matches: list[Match]) -> list[Topic]:
    """Path A: jobs, education, must-haves, results, then an open question."""
    plan = [
        ("Their current or most recent job: title, employer, dates and main duties",
         "What is your current or most recent job? Please give the job title, the employer, "
         "the start and end dates, and what you mainly do or did.", ""),
        ("The job before that, if they had one: title, employer, dates and main duties",
         "Did you have a job before that? If so, what were the title, the employer, the dates "
         "and your main work?", ""),
        ("Education and certificates: name, place and year",
         "What education and certificates do you have? Please give the name, the place and "
         "the year for each.", ""),
        *(_need_topic(m) for m in matches if m.must_have and m.worth_asking)
    ]
    plan = plan[: 3 + MOST_NEEDS] + [
        (UNPAID,
         "Have you done any part-time, unpaid or volunteer work? If so, where was it, when, and "
         "what did you do?", ""),
        ("Any project or earlier work that would help here",
         "Is there a project or some earlier work that would help here? What did you do, where "
         "and when?", ""),
        ("A result they are proud of, with a number if they have one",
         "What result at work or in your studies are you most proud of? If you know a number, "
         "such as time saved, please add it.", ""),
        ("Anything else they want this employer to know",
         "Is there anything else you want this employer to know, such as tools or languages "
         "you use?", ""),
    ]
    return _number(plan)


def topics_for_old_cv(matches: list[Match]) -> list[Topic]:
    """Path B: only must-haves that are not matched and that this person could plausibly have."""
    return _number(
        [_need_topic(m) for m in matches if m.must_have and m.worth_asking and m.status != "matched"]
    )


def close_topics(
    topics: list[Topic], closed: set[str], matches: list[Match], has_job: bool = False
) -> list[Topic]:
    """Close what is settled: named by the Interviewer, matched by a fact, or asked twice."""
    matched = {m.id for m in matches if m.status == "matched"}
    return [
        t.model_copy(update={"open": t.open and t.id not in closed and t.need not in matched
                             and not (has_job and t.about == UNPAID)
                             and t.asked < config.MAX_ASKS_PER_TOPIC})
        for t in topics
    ]


def first_open(topics: list[Topic]) -> Topic | None:
    """The next thing to ask about, or None when the interview is complete."""
    return next((t for t in topics if t.open), None)


def is_weak_match(matches: list[Match]) -> bool:
    """True when fewer than half of the must-haves are matched."""
    must = [m for m in matches if m.must_have]
    return bool(must) and sum(m.status == "matched" for m in must) * 2 < len(must)


def _need_topic(match: Match) -> tuple[str, str, str]:
    return (
        match.need,
        f"The job asks for this: {match.need}. Have you done something like it? If so, what "
        "was it, where, and what was your part?",
        match.id,
    )


def _number(plan: list[tuple[str, str, str]]) -> list[Topic]:
    return [
        Topic(id=f"T{n}", about=about, question=question, need=need)
        for n, (about, question, need) in enumerate(plan, 1)
    ]
