"""Both paths, both limits, pausing, and the planted lie."""

from itertools import permutations

from app import schemas as sc
from app.graph import _as_cv_line, _right_place, _told, _without_repeats, remove_lines
from tests.conftest import JOB


async def test_input_decides_the_path(run_a, run_b):
    await run_a.start()
    assert "interviewer_read_cv.v2" not in run_a.model.calls
    run_a.model.calls.clear()
    await run_b.start()
    assert "interviewer_read_cv.v2" in run_a.model.calls


async def test_text_that_is_not_a_job_stops_at_once(run_a, model):
    model.job_analyst = lambda _: sc.JobProfile(is_job_ad=False)
    state = await run_a.start()
    assert await run_a.waiting_at() == () and "matches" not in state


async def test_path_a_starts_with_a_question_and_no_form(run_a):
    state = await run_a.start()
    assert await run_a.waiting_at() == ("ask",)
    assert "current or most recent job" in state["turn"]["question"]


async def test_interview_stops_at_twelve_questions(run_a, model):
    """The candidate is vague for ever and the model always wants to ask more."""
    model.interviewer_answer = lambda _: sc.AnswerReading(
        answer_is="vague", follow_up=True, question=f"And then {len(model.calls)}?")
    await run_a.start()
    asked = 0
    while await run_a.waiting_at() == ("ask",):
        state = await run_a.answer("yes")
        asked += 1
        assert asked <= 12
    assert asked == state["questions_asked"] == 12
    assert await run_a.waiting_at() == ("review",)


async def test_one_follow_up_then_it_moves_on(run_a, model):
    model.interviewer_answer = lambda _: sc.AnswerReading(
        answer_is="vague", follow_up=True, question=f"Which tools {len(model.calls)}?")
    first = await run_a.start()
    second = await run_a.answer("some reports")
    third = await run_a.answer("reports")
    assert first["turn"]["topic"] == second["turn"]["topic"] == "T1" and third["turn"]["topic"] == "T2"


async def test_the_reason_for_a_question_speaks_to_the_person(run_a, model):
    """Seen on the live app: "Why I ask: The candidate has provided several useful details"."""
    for why, shown in (("The candidate gave useful details.", False), ("Results make a CV stronger.", True)):
        model.interviewer_answer = lambda _, why=why: sc.AnswerReading(
            answer_is="clear", question=f"What came next {len(model.calls)}?", why=why)
        await run_a.start()
        turn = (await run_a.answer("I ran a shop"))["turn"]
        assert turn["why"] and (turn["why"] == why) is shown


async def test_a_must_have_is_asked_about_by_name(run_a, model):
    """Seen on the live app: the question for a must-have was "Is there anything else?"."""
    model.interviewer_answer = lambda _: sc.AnswerReading(
        answer_is="clear", question=f"Is there anything else to add {len(model.calls)}?")
    state = await run_a.start()
    asked = []
    while await run_a.waiting_at() == ("ask",):
        asked.append(state["turn"])
        state = await run_a.answer("I ran a shop")
    needs = {t["id"] for t in state["topics"] if t["need"]}
    about_needs = [t["question"] for t in asked if t["topic"] in needs]
    assert about_needs and all(q.startswith("The job asks for this") for q in about_needs)
    assert len([t for t in asked if t["why"] == "Employers look for this first."]) == 1


async def test_a_question_about_another_need_is_not_used(run_a, model):
    """Seen in the evaluation: the turn for `clear written English` was spent on a question about Power BI."""
    model.interviewer_answer = lambda _: sc.AnswerReading(answer_is="clear", question=f"Have you used Tableau, number {len(model.calls)}?")
    state = await run_a.start()
    while await run_a.waiting_at() == ("ask",):
        about = next(t for t in state["topics"] if t["id"] == state["turn"]["topic"])
        assert not about["need"] or about["about"] in state["turn"]["question"]
        state = await run_a.answer("I ran a shop")


async def test_off_topic_brings_the_same_question_back(run_a, model):
    first = await run_a.start()
    model.interviewer_answer = lambda _: sc.AnswerReading(
        answer_is="off_topic", found=sc.ReadFacts(others=[sc.ReadOther(kind="other", text="joke", quote="joke")]))
    state = await run_a.answer("Tell me a joke")
    assert state["turn"]["question"] == first["turn"]["question"] and state["turn"]["note"]
    assert state["facts"] == [] and state["questions_asked"] == 1


async def test_that_is_enough_opens_the_review(run_a):
    await run_a.start()
    await run_a.answer("I ran a shop")
    await run_a.answer(stop=True)
    assert await run_a.waiting_at() == ("review",)


async def test_path_b_asks_only_about_plausible_must_haves(run_b):
    state = await run_b.start()
    assert [t["about"] for t in state["topics"]] == ["AWS"]
    await run_b.answer("I ran two test servers on AWS for a year")
    assert await run_b.waiting_at() == ("review",)


async def test_path_b_with_no_plausible_gap_asks_nothing(run_b, model):
    model.gaps["N3"] = ("missing", [], False)
    await run_b.start()
    assert await run_b.waiting_at() == ("review",)


async def test_a_close_fact_is_always_worth_a_question(run_b, model):
    """The real model called two needs close but not worth asking, so only one question came."""
    model.gaps |= {"N2": ("transferable", ["F3"], False), "N5": ("transferable", ["F3"], False)}
    state = await run_b.start()
    assert [t["need"] for t in state["topics"]] == ["N2", "N3"]  # N5 is only nice to have


async def test_a_repeated_line_is_written_once(run_b, model):
    honest = model.writer(None).lines
    again = honest[1].model_copy(update={"text": honest[1].text.rstrip(".").upper()})
    model.writer = lambda _: sc.Draft(lines=[*honest, again, honest[1]])
    state = await finish_b(run_b)
    assert len(state["draft"]) == len(honest)
    assert any("dropped 2 that repeated another" in step["said"] for step in state["activity"])


async def test_nearly_the_same_line_is_written_once(run_b, model):
    honest = model.writer(None).lines
    twin = honest[1].model_copy(update={"text": "Led the team of 8 that moved billing to Azure during 2023."})
    part = honest[1].model_copy(update={"text": "Led a team of 8 that moved billing to Azure."})
    model.writer = lambda _: sc.Draft(lines=[*honest, twin, part])
    texts = [c["text"] for c in (await finish_b(run_b))["draft"]]
    assert twin.text not in texts and part.text not in texts and honest[1].text in texts


def test_long_lines_that_differ_only_in_a_name_both_stay():
    text = "Managed stock counts, supplier orders, delivery plans and monthly reports {}."
    for one, two in (("for the Karachi warehouse", "for the Lahore warehouse"), ("in Excel", "in SAP")):
        lines = [{"section": "experience", "under": "F1", "text": text.format(end)} for end in (one, two)]
        assert _without_repeats(lines, []) == lines


def test_the_fuller_of_two_lines_stays_and_two_like_summaries_become_one():
    """Both were printed twice on the real AI."""
    line = lambda text, section="projects": {"section": section, "under": "", "text": text}  # noqa: E731
    short, full = line("Completed a 20-hour online Python course."), line("Completed a 20-hour online Python course in 2026.")
    assert _without_repeats([short, full], []) == _without_repeats([full, short], []) == [full]
    one = line("Marketing Lead with experience in campaign management, team leadership, and social media growth.", "summary")
    two = line("Marketing Lead with experience in team leadership, social media campaigns, and budget management.", "summary")
    assert _without_repeats([one, two], []) == [one]


def test_the_repeats_seen_on_the_live_app_are_gone():
    def lines(section, facts, *texts):
        return [{"section": section, "under": "F1", "fact_ids": facts, "text": t} for t in texts]
    report = lines("experience", ["F9"], "Make a weekly complaints report in Excel.",
                   "Create weekly complaints reports using Excel.")
    summary = lines("summary", ["F1", "F2"], "Customer Service Agent with experience in logistics support, "
                    "ticketing systems, and help article creation.", "Customer Service Agent with experience in "
                    "handling customer inquiries, logistics issues, and help article creation.")
    different = lines("experience", ["F2"], "Answer about 40 customer emails a day.", "Help people with missing orders.")
    assert len(_without_repeats(report, [])) == len(_without_repeats(summary, [])) == 1
    assert _without_repeats(different, []) == different


def one_fact(*texts, section="experience"):
    """Lines under one job that all come from the same fact."""
    return [{"section": section, "under": "F1", "fact_ids": ["F2"], "text": text} for text in texts]


def test_true_lines_that_only_look_alike_all_stay():
    """Half the words were enough to call two lines the same, so "Answer customer calls." was lost."""
    for pair in (one_fact("Answer customer emails.", "Answer customer calls."),
                 one_fact("Prepare monthly sales reports for the branch manager.",
                          "Prepare monthly stock reports for the branch manager."),
                 one_fact("Hired 5 shop staff.", "Trained 5 shop staff."),
                 one_fact("Moved stock to the Lahore shop.", "Moved stock from the Lahore shop."),
                 one_fact("Hired staff.", "Hired managers and trained staff."),
                 one_fact("Managed staff.", "Managed staff schedules."),
                 one_fact("Experienced in customer support.", "Experienced in technical support.", section="summary")):
        assert _without_repeats(pair, []) == pair
    same = one_fact("Answer customer calls.", "Answer customer calls.")
    two_jobs = [same[0], same[1] | {"under": "F7"}]
    assert _without_repeats(two_jobs, []) == two_jobs and len(_without_repeats(same, [])) == 1


def test_a_fuller_line_replaces_every_line_it_covers():
    """Only the first short line was replaced, so the stock dashboard was there twice."""
    sales, stock, both = one_fact("Built a sales dashboard.", "Built a stock dashboard.",
                                  "Built a sales dashboard and a stock dashboard.")
    for lines in permutations([sales, stock, both]):
        assert _without_repeats(list(lines), []) == [both]


async def test_a_refused_line_never_pushes_out_a_true_one(run_b, model):
    """The fuller line holds a lie. When it is removed, the short true line must still be there."""
    honest = model.writer(None).lines
    lie = honest[1].model_copy(update={"text": "Led a team of 8 that moved billing to Azure in 2023 and saved 40%."})
    drafts = iter([[*honest, lie], [lie], [lie]])
    model.writer = lambda _: sc.Draft(lines=next(drafts))
    state = await finish_b(run_b)
    assert state["report"]["removed"] == [lie.text]
    assert [c["text"] for c in state["draft"]] == [line.text for line in honest]


async def test_a_must_have_is_asked_about_before_it_can_close(run_a, model):
    """The real model once closed "clear written English" without asking."""
    model.interviewer_answer = lambda _: sc.AnswerReading(answer_is="clear", closed_topics=["T2", "T3", "T4", "T5"])
    await run_a.start()
    state = await run_a.answer("I have never had a job")
    assert state["turn"]["topic"] == "T4"  # the first must-have. T2 and T3 may close


async def test_work_without_a_job_is_kept_under_projects(run_a, model):
    """A graduate with no job history lost every true line, because the Writer called them experience."""
    model.writer = lambda _: sc.Draft(lines=[
        sc.Claim(section="experience", text="Studied 3 years of bus ticket sales with SQL.", fact_ids=["F1"])])
    await run_a.start()
    await run_a.answer("I studied 3 years of bus ticket sales with SQL")
    await run_a.answer(stop=True)
    state = await run_a.generate()
    assert state["report"]["removed"] == [] and state["draft"][0]["section"] == "projects"
    assert "bus ticket" in str(state["report"]["document"])


async def test_a_line_with_no_job_named_finds_its_own_job(run_b, model):
    honest = model.writer(None).lines
    model.writer = lambda _: sc.Draft(lines=[honest[0], honest[1].model_copy(update={"under": ""})])
    state = await finish_b(run_b)
    assert [c["under"] for c in state["draft"] if c["section"] == "experience"] == ["F1"]


async def test_after_the_last_ask_the_old_topic_is_left_alone(run_a, model):
    """The real model asked four times about SQL, although two asks are the limit."""
    model.interviewer_answer = lambda _: sc.AnswerReading(
        answer_is="vague", follow_up=True, question=f"More about that job {len(model.calls)}?")
    await run_a.start()
    await run_a.answer("some reports")
    state = await run_a.answer("reports")
    assert state["turn"]["topic"] == "T2" and "job before that" in state["turn"]["question"]


async def test_an_empty_draft_falls_back_to_the_old_cvs_own_words(run_b, model):
    """A nurse who applied for an accounting job got a CV with no lines at all."""
    model.writer = lambda _: sc.Draft(lines=[])
    state = await finish_b(run_b)
    assert [c["text"] for c in state["draft"]] == [
        "Bills are printed on time every month", "In charge of a team of 8 who moved billing to Azure in 2023"]


async def test_a_match_without_a_fact_is_not_a_match(run_b, model):
    model.gaps["N4"] = ("matched", ["F99"], False)
    state = await run_b.start()
    assert state["matches"][3]["status"] == "missing"


async def finish_b(run_b):
    await run_b.start()
    await run_b.answer("I ran two test servers on AWS for a year")
    return await run_b.generate()


async def test_path_b_reaches_a_scored_cv(run_b):
    state = await finish_b(run_b)
    report = state["report"]
    assert report["score_after"]["total"] > report["score_before"]["total"]
    text = str(report["document"])
    assert "Example Telecom" in text and "Married" not in text
    assert {"Moved", "Left out"} <= {c["type"] for c in report["changes"]}


async def test_a_planted_lie_is_refused_shown_and_removed(run_b, model):
    honest = model.writer(None).lines
    lies = [sc.Claim(section="experience", under="F1", text="Moved billing to Azure and saved 40%.", fact_ids=["F3"]),
            sc.Claim(section="experience", under="F1", text="Won an industry award for billing.", fact_ids=["F3"])]
    tries = []

    def writer(material):
        tries.append(1)
        return sc.Draft(lines=[*honest, *lies] if len(tries) == 1 else lies)

    def checker(material):
        blocks = material.split("LINE ")[1:]
        return sc.Verdicts(verdicts=[sc.ReadVerdict(
            line=int(b.split(":")[0]), supported="award" not in b, reason="No award in the facts") for b in blocks])

    model.writer, model.fact_checker = writer, checker
    state = await finish_b(run_b)
    assert len(tries) == state["tries"] == 3
    refused = [v for v in state["verdicts"] if not v["supported"]]
    assert {v["by"] for v in refused} == {"code", "fact_checker"} and len(refused) == 6
    assert len(state["report"]["removed"]) == 2
    assert "40%" not in str(state["report"]["document"]) and "award" not in str(state["report"]["document"])
    assert len(state["draft"]) == len(honest)


async def test_a_true_fact_stays_when_every_line_about_it_was_refused(run_b, model):
    """Seen on the live app: the best result of a CV was lost, because each new line added a cause to it."""
    first, team, bills, skill = model.writer(None).lines
    lie = bills.model_copy(update={"text": "Made billing faster, so bills are printed on time every month."})
    drafts = iter([[first, team, lie, skill], [lie], [lie]])
    model.writer = lambda _: sc.Draft(lines=next(drafts))
    model.fact_checker = lambda material: sc.Verdicts(verdicts=[
        sc.ReadVerdict(line=int(b.split(":")[0]), supported="faster" not in b, reason="No cause in the facts")
        for b in material.split("LINE ")[1:]])
    state = await finish_b(run_b)
    texts = [c["text"] for c in state["draft"]]
    assert lie.text in state["report"]["removed"] and lie.text not in texts
    assert "Bills are printed on time every month." in texts and "Bills are printed on time" in str(state["report"]["document"])


def test_only_words_that_can_stand_in_a_cv_are_used():
    def line(text, kind="duty"):
        return _as_cv_line(sc.Fact(id="F2", kind=kind, text=text, source="answer", where="Question 1", quote=text))
    assert line("I ran two shops") == "Ran two shops." and line("I also make a weekly report") == "Make a weekly report."
    result = "Helped with new barcode scanners in 2023, picking mistakes went from 4% to 1.5%"
    assert line(result) == result + "."
    assert line("I am responsible for stock") == line("After my articles, calls went down") == line("Excel", "skill") == ""


def after_refusal(facts, draft=(), under="F1"):
    """What the CV says after one refused line that named every fact. Each fact is (kind, text, its job)."""
    made = [sc.Fact(id=f"F{n}", kind=kind, text=text, under=job, source="cv", where="CV", quote=text, confirmed=True)
            for n, (kind, text, job) in enumerate([("job", "Clerk, Alpha Mills", ""), ("job", "Driver, Beta Foods", ""), *facts], 1)]
    line = {"section": "experience", "under": under, "text": "Refused.", "fact_ids": [f.id for f in made], "place": 1}
    state = remove_lines({"facts": [f.model_dump() for f in made], "draft": list(draft), "tries": 3,
                          "failed": [{"claim": line, "reason": "x"}], "job": JOB.model_dump()})
    return [(c["section"], c["under"], c["text"]) for c in state["draft"]]


def test_a_kept_fact_is_never_printed_in_a_wrong_place():
    """A delivery for Beta Foods was printed under Alpha Mills, where the refused line stood."""
    delivery = ("duty", "I delivered food to 30 shops a day", "F2")
    for under in ("F1", ""):
        assert after_refusal([delivery], under=under) == [("experience", "F2", "Delivered food to 30 shops a day.")]
    for fact in (("other", "Taught 12 children to read at a charity", ""), ("duty", "Counted stock", "F99"),
                 ("other", "Married with two children", "F1"), ("other", "I never used AWS", "F1"),
                 ("other", "I want to learn AWS", "F1"), ("other", "I have no experience with SAP", "F1"),
                 ("other", "I cannot drive", "F1"), ("skill", "I have not used SAP", ""),
                 ("duty", "I and a friend ran a shop", "F1"), ("duty", "[name] led 8 people", "F1"), ("duty", "x" * 500, "F1")):
        assert after_refusal([fact]) == []
    assert after_refusal([("duty", "We won the 2023 sales award", "F1")]) == [("experience", "F1", "We won the 2023 sales award.")]


def test_a_study_project_is_never_printed_under_a_job():
    """Seen in the evaluation: a university project stood under the shop where the person helped out."""
    facts = [sc.Fact(id="F1", kind="job", text="Example General Store", source="answer", where="", quote="x"),
             sc.Fact(id="F6", kind="duty", text="My project looked at 3 years of ticket sales", source="answer", where="", quote="x")]
    wrong = sc.Claim(section="experience", under="F1", text="Analysed three years of ticket sales.", fact_ids=["F6"])
    moved = _right_place(wrong, facts)
    assert (moved.section, moved.under) == ("projects", "")
    assert len(_without_repeats([moved.model_dump()], [moved.model_dump() | {"text": "Analysed 3 years of ticket sales."}])) == 1


async def test_a_second_try_does_not_say_accepted_lines_again(run_b, model):
    """Seen in the evaluation: after one refused line, the Writer sent the whole CV again in other words."""
    honest = model.writer(None).lines
    first = [sc.Claim(section="summary", text="Telecom manager with experience in billing and team work.", fact_ids=["F1"]),
             sc.Claim(section="experience", under="F1", text="Moved billing to Azure in 2023, leading a team of 8 people.", fact_ids=["F3"])]
    again = [sc.Claim(section="summary", text="Telecom specialist with experience in billing and team work.", fact_ids=["F1"]),
             sc.Claim(section="experience", under="F1", text="Moved billing to Azure in 2023 and led a team of 8 people.", fact_ids=["F3"]),
             sc.Claim(section="experience", under="F1", text="Printed bills on time every month.", fact_ids=["F2"])]
    lie = sc.Claim(section="experience", under="F1", text="Saved 40% on bills.", fact_ids=["F2"])
    model.writer = lambda material: sc.Draft(lines=again if "FAILED_LINES" in material else [*first, lie, honest[-1]])
    texts = [c["text"] for c in (await finish_b(run_b))["draft"]]
    assert texts == [first[0].text, first[1].text, "Printed bills on time every month.", "Azure"]


def test_a_new_word_from_the_facts_is_never_taken_for_a_repeat():
    """Two true lines can differ in one word. The second try may bring the other half of a fact."""
    said = "trained 5 clerks in packing and 5 clerks in billing"
    first = {"section": "experience", "under": "F1", "text": "Trained 5 clerks in packing.", "fact_ids": ["F3"]}
    assert not _told(first | {"text": "Trained 5 clerks in billing."}, [first], said)
    assert _told(first | {"text": "Trained five clerks for packing."}, [first], said)
    fact = "kept a tracker of test marks for 240 students, and it flagged students whose marks fell"
    kept = first | {"text": "Maintained a tracker for 240 students to flag students whose marks fell on a test."}
    assert _told(first | {"text": "Maintained a tracker to monitor test marks for 240 students and flag performance changes."}, [kept], fact)
    assert not _told(first | {"text": "Handled payroll."}, [first | {"text": "Kept books."}], "I kept books and paid staff")
    yearly = first | {"text": "Closed 35 cases annually, training clerks."}
    assert _told(first | {"text": "Closed 35 cases a year, training clerks."}, [yearly], "closed 35 cases a year, training clerks")


async def test_a_line_that_only_repeats_its_heading_is_left_out(run_b, model):
    """Seen in the evaluation: "Taught mathematics." stood under the heading "Taught mathematics, Example Grammar School"."""
    honest = model.writer
    model.writer = lambda m: sc.Draft(lines=[
        *honest(m).lines, sc.Claim(section="experience", under="F1", text="Operations manager at Example Telecom.", fact_ids=["F1"]),
        sc.Claim(section="skills", under="F1", text="Operations", fact_ids=["F1"])])
    texts = [c["text"] for c in (await finish_b(run_b))["draft"]]
    assert "Operations manager at Example Telecom." not in texts and "Operations" in texts  # a skill is no heading
    assert len(texts) == len(honest(None).lines) + 1


def test_a_project_without_a_job_is_kept_under_projects():
    """A student with no job would lose it. Charity work, or a project of an unknown job, still stays out."""
    project = "I built a website for my college"
    assert after_refusal([("project", project, "")]) == [("projects", "", "Built a website for my college.")]
    assert after_refusal([("project", project, "F1")]) == [("experience", "F1", "Built a website for my college.")]
    assert after_refusal([("project", project, "F99"), ("other", "Taught 12 children to read at a charity", "")]) == []


def test_true_facts_that_were_still_lost_now_stay():
    for said, printed in (
            ("I led a team of 8 and we moved the billing system to Azure in 2023",
             "Led a team of 8 and we moved the billing system to Azure in 2023."),
            ("I helped my manager check the yearly budget", "Helped my manager check the yearly budget."),
            ("Opened 3 sites in the US", "Opened 3 sites in the US."), ("I've trained 12 clerks", "Trained 12 clerks.")):
        assert after_refusal([("duty", said, "F1")]) == [("experience", "F1", printed)]
    assert after_refusal([("skill", "Excel", "")]) == [("skills", "", "Excel")]
    accepted = {"section": "experience", "under": "F1", "fact_ids": ["F3"], "place": 0}
    for half, whole in (("Sold tickets.", "Sold tickets and trained 12 clerks"),
                        ("Answer customer emails.", "Answer customer emails and calls")):
        assert after_refusal([("duty", whole, "F1")], [accepted | {"text": half}]) == [("experience", "F1", whole + ".")]
    told = accepted | {"text": "Trained 12 clerks and sold tickets at the door."}
    assert after_refusal([("duty", "Sold tickets and trained 12 clerks", "F1")], [told]) == [("experience", "F1", told["text"])]


async def test_a_line_without_a_verdict_does_not_pass(run_b, model):
    model.fact_checker = lambda _: sc.Verdicts(verdicts=[])
    state = await finish_b(run_b)
    passed = [v for v in state["verdicts"] if v["supported"]]
    assert {v["reason"] for v in passed} == {"These are the person's own words"}
    assert {c["text"].rstrip(".") for c in state["draft"]} <= {f["text"].rstrip(".") for f in state["facts"]}


async def test_the_fact_checker_judges_every_line_that_code_lets_pass(run_b):
    state = await finish_b(run_b)
    passed, own = [v for v in state["verdicts"] if v["supported"]], {f["text"] for f in state["facts"]}
    assert len(passed) == len(state["draft"])
    assert all(v["by"] == ("code" if v["claim"].rstrip(".") in own else "fact_checker") for v in passed)


async def test_the_persons_own_words_need_no_judge(run_b, model):
    """Seen in the evaluation: the Fact-Checker refused a line that stood word for word in the old CV."""
    model.fact_checker = lambda _: sc.Verdicts(verdicts=[])  # it refuses everything
    honest = model.writer(None).lines
    bigger = sc.Claim(section="experience", under="F1", text="Managed the billing of all bills every month.", fact_ids=["F2"])
    model.writer = lambda _: sc.Draft(lines=[*honest, bigger])
    state = await finish_b(run_b)
    at_once = [v["claim"] for v in state["verdicts"] if v["attempt"] == 1 and v["supported"]]
    assert at_once == ["Bills are printed on time every month", "Azure"] and bigger.text not in str(state["draft"])


async def test_unconfirmed_facts_never_reach_the_writer(run_b, model):
    await run_b.start()
    await run_b.answer(stop=True)
    facts = (await run_b.state())["facts"]
    for f in facts:
        f["confirmed"] = f["confirmed"] and f["text"] != "Excel"
    await run_b.generate(facts)
    sent = model.materials[model.calls.index("writer.v4")]
    assert "Azure" in sent and "Excel" not in sent and "Married" not in sent


async def test_a_model_failure_can_be_continued(run_a, model):
    """The answer is kept. The same step runs again with no new input."""
    from app.llm import ModelUnavailable
    working = model.interviewer_answer
    await run_a.start()

    def broken(_):
        raise ModelUnavailable("timeout")

    model.interviewer_answer = broken
    try:
        await run_a.answer("I ran a shop for 6 years")
    except ModelUnavailable:
        pass
    model.interviewer_answer = working
    state = await run_a._go(None)
    assert state["questions_asked"] == 1 and state["facts"][0]["text"] == "I ran a shop for 6 years"


async def test_a_weak_match_is_said_honestly(run_b, model):
    model.gaps |= {"N1": ("missing", [], False), "N2": ("missing", [], False), "N3": ("missing", [], False)}
    await run_b.start()
    state = await run_b.generate()
    assert state["report"]["weak_match"] and state["report"]["must_matched"] == 0
    assert state["report"]["must_total"] == sum(n.must_have for n in JOB.needs)


async def test_a_six_page_cv_is_cut_to_two_pages(run_b, model):
    honest = model.writer(None).lines
    long = [sc.Claim(section="experience", under="F1", fact_ids=["F3"], text="In charge of a team of 8 who moved billing to Azure in 2023, " + " ".join(
        word + chr(97 + n % 26) + chr(97 + n // 26) for word in ("alpha", "beta", "gamma", "delta", "sigma", "omega", "kappa", "theta")))
            for n in range(140)]
    model.writer = lambda material: sc.Draft(lines=[*honest, *long])
    report = (await finish_b(run_b))["report"]
    assert report["pages"] == 2 and report["shortened"] > 50
    assert "Example Telecom" in str(report["document"])
