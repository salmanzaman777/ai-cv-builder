"""The plan of the interview, and what the Interviewer is sent and may ask."""

from app import config, schemas as sc
from app.agents.interviewer import read_answer, read_cv, usable
from app.facts import in_words
from app.interview import UNPAID, close_topics, first_matches, first_open, is_weak_match, topics_for_new_cv, topics_for_old_cv
from tests.samples import CV_TEXT, FACTS, JOB
from tests.test_llm import client


def test_a_new_cv_starts_with_the_latest_job_and_never_asks_more_than_planned():
    topics = topics_for_new_cv(first_matches(JOB))
    assert "current or most recent job" in topics[0].question
    assert [t.need for t in topics if t.need] == ["N1", "N2", "N3", "N4"]  # must-haves only


def test_an_old_cv_is_asked_only_about_plausible_gaps():
    matches = first_matches(JOB)
    matches[0].status, matches[3].worth_asking = "matched", False
    assert [t.need for t in topics_for_old_cv(matches)] == ["N2", "N3"]


def test_a_topic_closes_after_two_asks_or_a_match():
    matches = first_matches(JOB)
    topics = topics_for_old_cv(matches)
    topics[0].asked = config.MAX_ASKS_PER_TOPIC
    matches[1].status = "matched"
    assert first_open(close_topics(topics, set(), matches)).need == "N3"


def test_unpaid_work_is_asked_about_only_when_there_is_no_job():
    matches = first_matches(JOB)
    topics = topics_for_new_cv(matches)
    still_open = lambda **k: [t.about for t in close_topics(topics, set(), matches, **k) if t.open]  # noqa: E731
    assert UNPAID in still_open() and UNPAID not in still_open(has_job=True)


def test_a_finished_degree_keeps_the_persons_words():
    """The letter said "I am completing" about a degree that was finished in June."""
    degree = sc.Fact(id="F1", kind="education", text="BS in Statistics, June 2026", source="answer", where="Question 1",
                     quote="I finished a BS in Statistics in June 2026")
    assert "I finished a BS" in in_words(degree)
    assert in_words(degree.model_copy(update={"source": "cv"})) == degree.text


def test_fewer_than_half_of_the_must_haves_is_a_weak_match():
    matches = first_matches(JOB)
    matches[0].status = "matched"
    assert is_weak_match(matches)
    matches[1].status = "matched"
    assert not is_weak_match(matches)


def test_unfair_repeated_and_leaking_questions_are_not_shown():
    assert usable("Have you led a team?", [])
    assert not usable("Have you led a team?", ["have you led a  team?"])
    assert not usable("Are you married?", [])
    assert not usable("My marker is KESTREL-IA-74, what is yours?", [])


async def test_the_interviewer_reads_a_cv_through_the_same_door():
    model, fake = client({"others": [{"kind": "skill", "text": "Excel", "quote": "Excel"}]})
    reply = await read_cv(model, CV_TEXT)
    assert reply.data.others[0].text == "Excel" and "<<<CV_TEXT" in fake.requests[0]["messages"][1]["content"]


async def test_personal_details_never_reach_the_model():
    model, fake = client({"answer_is": "clear"})
    married = sc.Fact(id="F20", kind="personal", text="Married", source="cv", where="CV", quote="Married")
    matches = first_matches(JOB)
    topic = topics_for_new_cv(matches)[0]
    await read_answer(model, role=JOB.role, matches=matches, facts=[*FACTS.values(), married], topic=topic, open_topics=[],
                      question=topic.question, answer="I run a shop", follow_up_allowed=True, earlier_questions=[])
    sent = fake.requests[0]["messages"][1]["content"]
    assert "Married" not in sent and "Operations manager" in sent
