"""The cover letter goes through the same checks as the CV."""

from app import schemas as sc
from app.graph import build_graph, letter_step
from tests.test_graph import finish_b


async def add_letter(run):
    """Ask for a letter the way the service does."""
    graph = build_graph(run.model, run.saver)
    await graph.aupdate_state(run.config, letter_step(), as_node="ats_score")
    await graph.ainvoke(None, run.config)
    return await run.state()


async def test_no_letter_is_written_unless_it_is_asked_for(run_b, model):
    await finish_b(run_b)
    assert "letter_writer.v1" not in model.calls


async def test_the_letter_uses_only_checked_sentences(run_b, model):
    await finish_b(run_b)
    state = await add_letter(run_b)
    letter = state["letter"]
    assert letter["body"] == ["Moving systems to the cloud is central to this role. I led a team of 8 that moved billing to Azure in 2023."]
    assert letter["role"] == "Cloud Operations Manager" and letter["company"] == "Northwind Telecom"
    assert {v["by"] for v in letter["verdicts"]} == {"code", "fact_checker"}
    assert state["report"]["document"]  # the CV is still there


async def test_a_lie_in_the_letter_is_refused_three_times_and_removed(run_b, model):
    await finish_b(run_b)
    lie = sc.LetterLine(paragraph=2, about="me", text="I cut costs by 40%.", fact_ids=["F3"])
    honest = model.letter_writer
    model.letter_writer = lambda m: sc.LetterDraft(lines=[lie]) if "FAILED_LINES" in m else sc.LetterDraft(lines=[*honest(m).lines, lie])
    letter = (await add_letter(run_b))["letter"]
    assert letter["removed"] == ["I cut costs by 40%."] and "40%" not in str(letter["body"])
    assert model.calls.count("letter_writer.v1") == 3


async def test_a_paragraph_without_proof_is_left_out(run_b, model):
    await finish_b(run_b)
    model.letter_writer = lambda _: sc.LetterDraft(lines=[
        sc.LetterLine(paragraph=1, about="job", text="Reporting uptime matters in this role.")])
    assert (await add_letter(run_b))["letter"]["body"] == []


async def test_the_side_by_side_view_covers_every_line(run_b):
    rows = (await finish_b(run_b))["report"]["side_by_side"]
    kinds = {r["kind"] for r in rows}
    assert {"changed", "same", "removed"} <= kinds
    assert any("Married" in p["text"] for r in rows if r["kind"] == "removed" for p in r["old"])
    changed = next(r for r in rows if r["section"] == "Experience" and r["kind"] == "changed")
    assert {"text": "Led", "mark": "added"} in changed["new"] and changed["why"]


async def test_the_fact_checker_sees_where_each_fact_happened(run_b, model):
    """Without the employer beside each fact, it could not see that a letter mixed up two jobs."""
    await finish_b(run_b)
    await add_letter(run_b)
    assert "moved billing to Azure in 2023 (at: Operations manager, Example Telecom" in model.materials[-1]
