"""Both paths through the API, on a real Postgres, and every reply code.

Needs TEST_DATABASE_URL, an empty database that the tests may use. Skipped without it.
"""

import asyncio
import io

import docx
import pytest
from pypdf import PdfReader

from app import config, schemas as sc
from app.llm import FreeUnitsUsedUp, ModelUnavailable
from tests.api.conftest import DATABASE, browser
from tests.samples import CV_TEXT, JOB_TEXT
from tests.test_reading import docx_with, pdf_with

pytestmark = pytest.mark.skipif(not DATABASE, reason="TEST_DATABASE_URL is not set")
CV_FILE = docx_with("Sana Sample", "sana@example.com", *CV_TEXT.splitlines()[1:], "Hidden details stay hidden here " * 3)
FORM = {"name": "Sana Sample", "job_text": JOB_TEXT}
CONTACT = {"contact": {"name": "Sana Sample", "email": "sana@example.com"}}


async def start(web, cv=None, **changes):
    files = {"cv": ("cv.docx", cv)} if cv else None
    return await web.post("/sessions", data=FORM | changes, files=files)


async def answer(web, session, number, text="I ran a shop for 6 years", enough=False):
    return await web.post(f"/sessions/{session}/answers", json={"question": number, "answer": text, "enough": enough})


async def test_path_a_from_first_request_to_both_files(web):
    reply = await start(web)
    assert reply.status_code == 201
    view = reply.json()
    session = view["id"]
    assert view["path"] == "A" and view["stage"] == "interview" and view["question"]["number"] == 1
    assert (await web.post(f"/sessions/{session}/cv", json=CONTACT)).status_code == 409  # too early
    for number in (1, 2, 3):
        reply = await answer(web, session, number, f"I ran shop {number} in Lahore")
        assert reply.status_code == 200, reply.text
    assert (await answer(web, session, 4, enough=True)).json()["stage"] == "review"
    reply = await web.post(f"/sessions/{session}/cv", json=CONTACT)
    assert reply.status_code == 201 and reply.json()["stage"] == "done"
    assert (await web.post(f"/sessions/{session}/cv", json=CONTACT)).status_code == 201  # safe to send again


async def finish_b(web):
    session = (await start(web, CV_FILE)).json()["id"]
    reply = await answer(web, session, 1, "I ran two test servers on AWS for a year")
    assert reply.json()["stage"] == "review", reply.text
    return session, (await web.post(f"/sessions/{session}/cv", json=CONTACT))


async def test_path_b_files_report_and_delete(web, world):
    session, reply = await finish_b(web)
    assert reply.status_code == 201
    pdf = PdfReader(io.BytesIO((await web.get(f"/sessions/{session}/cv.pdf")).content)).pages[0].extract_text()
    word = "\n".join(p.text for p in docx.Document(io.BytesIO((await web.get(f"/sessions/{session}/cv.docx")).content)).paragraphs)
    for part in ("Sana Sample", "sana@example.com", "Operations manager, Example Telecom", "2020 – 2024", "Azure"):
        assert part in pdf and part in word
    report = (await web.get(f"/sessions/{session}/report")).json()
    assert report["score_before"]["total"] < report["score_after"]["total"] and report["changes"]
    steps = (await web.get(f"/sessions/{session}/activity")).json()
    assert {"Job analyst", "Interviewer", "Writer", "Fact-Checker"} <= {s["who"] for s in steps["steps"]}
    assert (await web.delete(f"/sessions/{session}")).status_code == 204
    assert (await web.get(f"/sessions/{session}")).status_code == 404
    async with world.pool.connection() as c:
        for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes", "cv_sessions"):
            assert await (await c.execute(f"select 1 from {table}")).fetchone() is None


async def test_a_cover_letter_and_every_design_can_be_downloaded(web, world):
    session = (await start(web, CV_FILE)).json()["id"]
    assert (await web.post(f"/sessions/{session}/letter")).status_code == 409  # the CV comes first
    await answer(web, session, 1, enough=True)
    await web.post(f"/sessions/{session}/cv", json=CONTACT)
    assert (await web.get(f"/sessions/{session}/letter.pdf")).status_code == 409
    view = (await web.post(f"/sessions/{session}/letter")).json()
    assert view["stage"] == "done" and view["letter"]["paragraphs"][1] == (
        "I am applying for the Cloud Operations Manager position at Northwind Telecom.")
    assert (await web.post(f"/sessions/{session}/letter")).status_code == 201  # sent twice, written once
    assert world.model.calls.count("letter_writer.v1") == 1
    for design in ("simple", "classic", "modern"):
        for name in ("cv.pdf", "cv.docx", "letter.pdf", "letter.docx"):
            assert (await web.get(f"/sessions/{session}/{name}?template={design}")).status_code == 200
    assert (await web.get(f"/sessions/{session}/cv.pdf?template=other")).status_code == 422
    listed = (await web.get("/sessions")).json()
    assert listed[0]["role"] == "Cloud Operations Manager" and listed[0]["score"] == view["report"]["score_after"]["total"]


async def test_nothing_private_is_readable_in_the_database_or_the_logs(web, world, caplog):
    caplog.set_level("DEBUG", logger="cv")
    await finish_b(web)
    async with world.pool.connection() as c:
        for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes", "cv_sessions", "cv_counts"):
            for row in await (await c.execute(f"select * from {table}")).fetchall():
                assert not any(w in str(row) for w in ("Sana", "Telecom", "test servers", "Northwind")), table
    assert caplog.records and not any(w in caplog.text for w in ("Sana", "Telecom", "test servers", "Northwind"))


async def test_the_model_never_sees_contact_details(web, world):
    await finish_b(web)
    assert not any(w in m for m in world.model.materials for w in ("Sana", "Sample", "sana@example.com"))


@pytest.mark.parametrize("change, status", [
    ({"job_text": ""}, 400), ({"job_text": "Cook wanted"}, 400), ({"job_text": "x " * 9000}, 422), ({"name": ""}, 422)])
async def test_wrong_text_gets_the_right_code(web, change, status):
    reply = await start(web, **change)
    assert reply.status_code == status and set(reply.json()) == {"error", "message"}


@pytest.mark.parametrize("make", [lambda: docx_with(JOB_TEXT), lambda: pdf_with(JOB_TEXT.split(". ")), lambda: JOB_TEXT.encode()])
async def test_the_job_may_come_as_a_file(web, world, make):
    reply = await web.post("/sessions", data={"name": "Sana Sample"}, files={"job": ("job", make())})
    assert reply.status_code == 201, reply.text
    assert "Northwind Telecom" in world.model.materials[0]


async def test_a_text_cv_takes_path_b(web):
    assert (await start(web, (CV_TEXT + "\n" + "More about the same work. " * 5).encode())).json()["path"] == "B"


async def test_a_recipe_is_refused_and_does_not_cost_a_place(web, world):
    world.model.job_analyst = lambda _: sc.JobProfile(is_job_ad=False)
    assert (await start(web)).json()["error"] == "not_a_job"
    rows = await world.store._run("select n from cv_counts where key = 'public'")
    assert rows[0]["n"] == 0 and not await world.store._run("select 1 from cv_sessions")


@pytest.mark.parametrize("data, status", [(b"\xff\xd8\xff photo", 415), (pdf_with(["scan"]), 400), (b"%PDF-" + b"0" * 4_200_000, 413)])
async def test_wrong_files_get_the_right_code(web, data, status):
    assert (await start(web, data)).status_code == status


async def test_another_browser_sees_nothing(web):
    session = (await start(web)).json()["id"]
    async with browser() as other:
        await other.post("/auth/guest")
        assert (await other.get(f"/sessions/{session}")).status_code == 404
        assert (await other.delete(f"/sessions/{session}")).status_code == 404
    assert (await web.get(f"/sessions/{session}")).status_code == 200


async def test_a_form_from_another_site_is_refused(web):
    for headers in ({"sec-fetch-site": "cross-site"}, {"origin": "https://bad.example"}):
        assert (await web.post("/sessions", data=FORM, headers=headers)).status_code == 403


async def test_five_equal_answers_save_one(web, world):
    session = (await start(web)).json()["id"]
    replies = await asyncio.gather(*(answer(web, session, 1) for _ in range(5)))
    assert sorted(r.status_code for r in replies) == [200, 409, 409, 409, 409]
    assert (await web.get(f"/sessions/{session}")).json()["question"]["number"] == 2


async def test_empty_and_long_answers(web):
    session = (await start(web)).json()["id"]
    assert (await answer(web, session, 1, "  ")).status_code == 422
    assert (await answer(web, session, 1, "x" * 2001)).status_code == 422
    assert (await answer(web, session, 99)).status_code == 422
    assert (await answer(web, session, 3)).status_code == 409


async def test_a_model_failure_gives_503_and_the_work_is_kept(web, world):
    session = (await start(web)).json()["id"]
    working = world.model.interviewer_answer

    def broken(_):
        raise ModelUnavailable("timeout")

    world.model.interviewer_answer = broken
    assert (await answer(web, session, 1)).status_code == 503
    assert (await web.get(f"/sessions/{session}")).json()["stage"] == "stopped"
    world.model.interviewer_answer = working
    view = (await web.post(f"/sessions/{session}/continue")).json()
    assert view["question"]["number"] == 2 and len(view["facts"]) == 1


async def test_a_start_that_fails_does_not_count_and_says_what_is_true(web, world, monkeypatch):
    monkeypatch.setattr(config, "NEW_CVS_PUBLIC", 1)
    working = world.model.job_analyst

    def broken(_):
        raise ModelUnavailable("busy")

    world.model.job_analyst = broken
    reply = await start(web)
    assert reply.status_code == 503 and "saved" not in reply.json()["message"]  # nothing is saved yet
    world.model.job_analyst = working
    assert (await start(web)).status_code == 201


async def test_used_up_units_say_when_to_come_back(web, world):
    session = (await start(web)).json()["id"]

    def used_up(_):
        raise FreeUnitsUsedUp("RateLimitError")

    world.model.interviewer_answer = used_up
    reply = await answer(web, session, 1)
    assert reply.status_code == 429 and reply.json()["error"] == "daily_limit"
    assert (await web.get(f"/sessions/{session}")).json()["stage"] == "stopped"


async def test_daily_limits_and_the_review_code(web, monkeypatch):
    monkeypatch.setattr(config, "NEW_CVS_PUBLIC", 2)
    codes = [(await start(web)).status_code for _ in range(3)]
    assert codes == [201, 201, 429]
    assert (await start(web, review_code="wrong")).status_code == 429
    assert (await start(web, review_code="let-osama-in")).status_code == 201


async def test_many_at_once_never_pass_the_limit(world):
    results = await asyncio.gather(*(world.store.take("public", 7) for _ in range(40)))
    assert sum(results) == 7


async def test_too_many_requests_in_a_minute(web, monkeypatch):
    monkeypatch.setattr(config, "REQUESTS_PER_MINUTE", 3)
    codes = [(await web.get("/sessions/none")).status_code for _ in range(4)]
    assert codes[-1] == 429


async def test_facts_that_disagree_must_be_settled(web, world):
    session = (await start(web, CV_FILE)).json()["id"]
    world.model.interviewer_answer = lambda _: sc.AnswerReading(answer_is="clear", found=sc.ReadFacts(others=[
        sc.ReadOther(kind="duty", under="F1", text="We moved billing in 2020", quote="We moved billing in 2020", contradicts="F3")]))
    facts = (await answer(web, session, 1, "We moved billing in 2020")).json()["facts"]
    assert facts[-1]["contradicts"] == "F3"
    assert (await web.post(f"/sessions/{session}/cv", json=CONTACT)).json()["error"] == "choose_one"
    keep = CONTACT | {"facts": [{"id": facts[-1]["id"], "confirmed": False}]}
    assert (await web.post(f"/sessions/{session}/cv", json=keep)).status_code == 201


async def test_an_edited_employer_is_the_candidates_own_word(web, world):
    session = (await start(web, CV_FILE)).json()["id"]
    await answer(web, session, 1, enough=True)
    body = CONTACT | {"facts": [{"id": "F1", "text": "x", "fixed": {
        "title": "Operations manager", "employer": "Example Mobile", "start": "2020", "end": "2024"}}],
        "added": ["Speaks Urdu and English"]}
    assert (await web.post(f"/sessions/{session}/cv", json=body)).status_code == 201
    view = (await web.get(f"/sessions/{session}")).json()
    assert view["facts"][0]["source"] == "edit" and view["facts"][0]["text"] == "Operations manager, Example Mobile (2020 to 2024)"
    assert "Speaks Urdu" in world.model.materials[world.model.calls.index("writer.v4")]


async def test_old_sessions_are_deleted_by_the_hourly_check(web, world):
    session = (await start(web)).json()["id"]
    await world.store._run("update cv_sessions set created_at = now() - interval '8 days'")
    assert (await web.get("/health")).json()["old_sessions_deleted"] == 1
    assert (await web.get(f"/sessions/{session}")).status_code == 404


async def test_the_api_page_has_words_for_every_route(web):
    spec = (await web.get("/openapi.json")).json()
    for path, methods in spec["paths"].items():
        for route in methods.values():
            assert route.get("summary") and route.get("description"), path
            good = next(r for code, r in route["responses"].items() if code.startswith("2"))
            if "json" in str(good.get("content")):
                assert "example" in good["content"]["application/json"], path
    assert (await web.get("/docs")).status_code == 200
