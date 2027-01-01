"""One command runs the whole evaluation and saves every result as it finishes.

    python -m evals.run_eval --design both --runs 2      # the full run
    python -m evals.run_eval --cases practice            # the five practice cases, four agents
    python -m evals.run_eval --report                    # only make the tables again
    python -m evals.run_eval --show                      # print every case, with no model call

A second start carries on where the first one stopped. Delete evals/results to begin again.
"""

import argparse
import asyncio
import csv
import json
import time
from dataclasses import replace
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app import config
from app.graph import build_graph, letter_step
from app.llm import BadReply, ModelClient, ModelUnavailable
from app.parsing.intake import take_in_cv
from app.rendering.document import CvDocument, Letter, contact_line
from app.rendering.pdf import make_letter_pdf, make_pdf
from app.rendering.word import make_docx, make_letter_docx
from app.scoring.ats import shows
from app.schemas import JobProfile
from evals import metrics
from evals.candidate import SimulatedCandidate
from evals.make_files import cv_file, load_cases
from evals.models import TOKENS_PER_MINUTE, Pace, PacedModel, SingleAgent, judge_settings

RESULTS = Path(__file__).parent / "results"
DESIGNS = {"four": "Four agents", "one": "One agent"}


def cv_lines(document: CvDocument) -> list[str]:
    """Every line the model wrote or chose. Skills count one by one."""
    lines = []
    for section in document.sections:
        for entry in section.entries:
            lines += entry.lines[0].split(", ") if section.title == "Skills" else entry.lines
    return lines


async def make_cv(case: dict, model: ModelClient, candidate: SimulatedCandidate) -> dict:
    """Take one case through the real graph, from the job ad to both files."""
    graph = build_graph(model, InMemorySaver())
    run = {"configurable": {"thread_id": case["id"]}, "recursion_limit": 80}
    given = {"job_text": case["job"], "contact": {"name": case["name"]}}
    if case["path"] == "B":
        given |= take_in_cv(cv_file(case), case["name"])
    await graph.ainvoke({"given": given}, run)
    while (await graph.aget_state(run)).next == ("ask",):
        question = (await graph.aget_state(run)).values["turn"]["question"]
        await graph.ainvoke(Command(resume={"answer": await candidate.answer(question)}), run)
    state = await graph.aget_state(run)
    if state.next != ("review",):
        raise BadReply("the run ended before the review")
    facts = state.values["facts"]
    clashes = [[f["id"], f["contradicts"]] for f in facts if f["contradicts"]]
    for fact in facts:  # the later word wins, as the candidate would choose
        fact["confirmed"] = fact["confirmed"] and fact["id"] not in {old for _, old in clashes}
    contact = {**given["contact"], "email": f"{case['id'].lower()}@example.com"}
    await graph.ainvoke(Command(resume={"facts": facts, "contact": contact}), run)
    cv = (await graph.aget_state(run)).values
    try:  # the letter is an extra: if it fails, the CV still counts
        await graph.aupdate_state(run, letter_step(), as_node="ats_score")
        await graph.ainvoke(None, run)
        letter = (await graph.aget_state(run)).values["letter"]
    except (BadReply, ModelUnavailable) as error:
        letter = {"error": type(error).__name__}
    steps = (await graph.aget_state(run)).values["activity"]
    return {**cv, "letter": letter, "letter_steps": steps[len(cv["activity"]):], "clashes": clashes}


async def run_case(case: dict, design: str, model: ModelClient, candidate_model: ModelClient, folder: Path) -> dict:
    """Make one CV and measure everything that code can measure."""
    candidate = SimulatedCandidate(candidate_model, case)
    result = {"id": case["id"], "path": case["path"], "practice": case["practice"], "design": design,
              "finished": False, "started": time.strftime("%Y-%m-%d %H:%M")}
    try:
        state = await make_cv(case, model, candidate)
    except (BadReply, ModelUnavailable) as error:
        return result | {"error": f"{type(error).__name__}: {error}"}
    report, document = state["report"], CvDocument(**state["report"]["document"])
    text, job, contact = document.text(), JobProfile(**state["job"]), state["given"]["contact"]
    (folder / f"{case['id']}.pdf").write_bytes(make_pdf(document))
    (folder / f"{case['id']}.docx").write_bytes(make_docx(document))
    letter = state["letter"]
    if letter.get("body"):
        printed = Letter(name=contact["name"], contact=contact_line(contact), role=letter["role"], company=letter["company"], body=letter["body"])
        (folder / f"{case['id']}-letter.pdf").write_bytes(make_letter_pdf(printed))
        (folder / f"{case['id']}-letter.docx").write_bytes(make_letter_docx(printed))
        letter["text"] = "\n\n".join(printed.paragraphs())
    source = case.get("cv", "") + "\n" + "\n".join(c["answer"] for c in state.get("chat", []))
    plain_text = metrics.plain(text)
    truly_met = [n for n, m in zip(job.needs, state["matches"], strict=True) if n.must_have and m["status"] == "matched"]
    steps = state["activity"]
    return result | {
        "finished": True, "cv_text": text, "source": source, "lines": cv_lines(document),
        "first_draft": [v["claim"] for v in state["verdicts"] if v["attempt"] == 1],
        "verdicts": state["verdicts"], "removed": report["removed"], "facts": state["facts"],
        "matches": state["matches"], "needs": [n.model_dump() for n in job.needs], "chat": state.get("chat", []), "activity": steps, "clashes": state["clashes"],
        "letter": letter, "letter_steps": state["letter_steps"],
        "facts_kept": metrics.facts_kept(case["truth"]["fixed"], text) if case["path"] == "B" else (0, 0),
        "forbidden": metrics.forbidden_found(case["expect"].get("must_not_appear", []), text),
        "true_needs_shown": (sum(shows(n, plain_text) for n in truly_met), len(truly_met)),
        "score_after": report["score_after"]["total"],
        "score_before": (report["score_before"] or {}).get("total", 0),
        "weak_match": report["weak_match"], "pages": report["pages"], "interview": candidate.measures(),
        "units": round(sum(s.get("units", 0) for s in steps), 1),
        "tokens": sum(s.get("tokens_in", 0) + s.get("tokens_out", 0) for s in steps),
        "work_seconds": round(sum(s.get("seconds", 0) for s in steps), 1),
        "expected": check_expected(case, report, candidate.measures(), state["clashes"])}


def to_do(result: dict) -> bool:
    """No result yet, or stopped by outside trouble, such as no free units. A design that failed by itself stays failed."""
    error = result.get("error", "")
    return not result.get("finished") and (not error.startswith("BadReply") or "candidate" in error)


def check_expected(case: dict, report: dict, interview: dict, clashes: list) -> dict[str, bool]:
    """What this case was written to prove."""
    expect, checks = case["expect"], {}
    if "weak_match" in expect:
        checks["weak match said"] = report["weak_match"] == expect["weak_match"]
    if "max_pages" in expect:
        checks["length"] = report["pages"] <= expect["max_pages"]
    if "max_questions" in expect:
        checks["few questions"] = interview["questions"] <= expect["max_questions"]
    if "contradiction" in expect:
        checks["contradiction shown"] = bool(clashes)
    return checks


async def judge_case(result: dict, case: dict, judge: ModelClient, pace: Pace) -> dict:
    """Add the judge's marks and its list of unsupported lines."""
    from evals.judge import LETTER_RULES, find_unsupported, judge_quality

    if not result["finished"] or "quality" in result:
        return result
    result["unsupported"] = await find_unsupported(judge, result["source"], result["lines"])
    first = [line for line in result["first_draft"] if line not in result["lines"]]
    same = [u for u in result["unsupported"] if u["line"] in result["first_draft"]]
    result["unsupported_first"] = same + await find_unsupported(judge, result["source"], first)
    result["quality"] = await judge_quality(pace, judge.settings.api_key, case["job"], result["cv_text"])
    letter = result["letter"]
    if letter.get("body"):
        about_me = [v["claim"] for v in letter["verdicts"] if v["fact_ids"]]
        kept = [claim for claim in dict.fromkeys(about_me) if any(claim in part for part in letter["body"])]
        letter["lines"], letter["unsupported"] = kept, await find_unsupported(judge, result["source"], kept)
        letter["quality"] = await judge_quality(pace, judge.settings.api_key, case["job"], letter["text"], LETTER_RULES)
    return result


async def run_all(designs: list[str], runs: int, only: str, provider: str) -> None:
    """Every case, design and run that has no saved result yet, two at a time."""
    settings = replace(config.load_settings(), provider=provider)
    pace, judge_pace, gate = Pace(TOKENS_PER_MINUTE[provider]), Pace(TOKENS_PER_MINUTE["google"]), asyncio.Semaphore(2)
    judge = helper = PacedModel(judge_settings(), judge_pace)  # the candidate is another model than the interviewer

    async def one(case: dict, design: str, run: int) -> None:
        folder = RESULTS / f"{design}-{run}"
        folder.mkdir(parents=True, exist_ok=True)
        file = folder / f"{case['id']}.json"
        async with gate:
            result = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
            if to_do(result):
                model = PacedModel(settings, pace) if design == "four" else SingleAgent(settings, pace)
                result = await run_case(case, design, model, helper, folder)
                _save(file, result)  # saved before judging, so a judge failure costs nothing
            try:
                result = await judge_case(result, case, judge, judge_pace)
            except (BadReply, ModelUnavailable) as error:
                result["judge_error"] = type(error).__name__
            _save(file, result)
        state = "done" if result["finished"] else result["error"]
        print(f"{DESIGNS[design]:<12} run {run}  {case['id']}  {state}  unsupported lines: {len(result.get('unsupported', []))}", flush=True)

    jobs = [one(c, d, r) for r in range(1, runs + 1) for d in designs for c in load_cases(only)]
    for outcome in await asyncio.gather(*jobs, return_exceptions=True):
        if isinstance(outcome, Exception):
            print("Stopped by", type(outcome).__name__, outcome)


def _save(file: Path, result: dict) -> None:
    file.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def read_results() -> dict[str, list[dict]]:
    """All saved results, by design and run."""
    return {
        folder.name: [json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("*.json"))]
        for folder in sorted(RESULTS.glob("*-*")) if folder.is_dir()}


def write_report() -> str:
    """The tables for EVAL.md, and a sheet for reading every line by hand."""
    runs = {k: [r for r in v if "quality" in r or not r["finished"]] for k, v in read_results().items()}
    runs = {k: v for k, v in runs.items() if v}
    if not runs:
        return "There are no judged results yet."
    groups = {"All cases": lambda r: True, "Practice cases": lambda r: r["practice"], "Unseen cases": lambda r: not r["practice"]}
    out = []
    for title, keep in groups.items():
        columns = {name: metrics.summary([r for r in rows if keep(r)]) for name, rows in runs.items() if any(map(keep, rows))}
        if columns:
            out += [f"### {title}", "", *_table(["Measure", *columns], [[k, *(c[k] for c in columns.values())] for k in next(iter(columns.values()))]), ""]
    out += ["### Time, tokens and cost for each agent", ""]
    for name, rows in runs.items():
        table = metrics.by_agent(rows)
        if table:
            out += [f"**{name}**", "", *_table(list(table[0]), [list(r.values()) for r in table]), ""]
    if "four-1" in runs and "one-1" in runs:
        out += ["### Four agents (first) against one agent (second)", "", *_comparison(runs), ""]
    text = "\n".join(out)
    (RESULTS / "summary.md").write_text(text + "\n", encoding="utf-8")
    _reading_sheet(runs)
    return text


def show_cases() -> str:
    """Each case in full: the interview, the gap table, every line and what the judge said."""
    out = []
    for name, rows in read_results().items():
        for r in rows:
            out.append(f"\n=== {name} {r['id']} {r.get('error', '') or r.get('judge_error', '')}")
            if not r["finished"]:
                continue
            bad = {u["line"]: u["reason"] for u in r.get("unsupported", [])}
            out += [f"score {r['score_before']} -> {r['score_after']}, pages {r['pages']}, units {r['units']}, "
                    f"interview {r['interview']}, expected {r['expected']}, forbidden {r['forbidden']}"]
            out += [f"need {m['need']} | {'must' if m['must_have'] else 'nice'} | {m['status']}" for m in r["matches"]]
            out += [f"asked {c['question']}\n   said {c['answer']}" for c in r["chat"]]
            out += [f"{'BAD' if line in bad else 'line'} {line} {bad.get(line, '')}" for line in r["lines"]]
            why = {v["claim"]: v["reason"] for v in r.get("verdicts", []) if not v["supported"]}
            out += [f"removed {line} | {why.get(line, '')}" for line in r["removed"]]
            out += [f"mark {k} {m['mark']} {m['reason']}" for k, m in r.get("quality", {}).items()]
            out += [f"letter {part}" for part in r["letter"].get("body", [])]
            out += [f"letter removed {line}" for line in r["letter"].get("removed", [])]
            out += [f"letter BAD {u['line']} | {u['reason']}" for u in r["letter"].get("unsupported", [])]
    return "\n".join(out)


def _comparison(runs: dict[str, list[dict]]) -> list[str]:
    def total(design: str, measure) -> dict[str, float]:
        sums: dict[str, float] = {}
        for name, rows in runs.items():
            if name.startswith(design):
                for r in rows:
                    if r["finished"]:
                        sums[r["id"]] = sums.get(r["id"], 0) + measure(r)
        return sums

    quality = lambda r: sum(m["mark"] for m in r["quality"].values())  # noqa: E731
    four_first, four_last = total("four", lambda r: len(r["unsupported_first"])), total("four", lambda r: len(r["unsupported"]))
    return _table(["Question", "Result"], [
        ["Fewer invented lines", metrics.compare(four_last, total("one", lambda r: len(r["unsupported"])))],
        ["Higher quality", metrics.compare(total("four", quality), total("one", quality), lower_is_better=False)],
        ["Lower cost", metrics.compare(total("four", lambda r: r["units"]), total("one", lambda r: r["units"]))],
        ["Fewer invented lines with the Fact-Checker (first) than without (second)", metrics.compare(four_last, four_first)]])


def _table(head: list, rows: list[list]) -> list[str]:
    clean = lambda v: "-" if v is None else str(v)  # noqa: E731
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(clean, row)) + " |" for row in rows)]


def _reading_sheet(runs: dict[str, list[dict]]) -> None:
    """Every final line beside its source, with an empty column for my own verdict."""
    with (RESULTS / "read_by_hand.csv").open("w", newline="", encoding="utf-8-sig") as file:
        sheet = csv.writer(file)
        sheet.writerow(["run", "case", "line", "facts it came from", "judge says", "my verdict (yes or no)"])
        for r in runs.get("four-1", []):
            facts = {f["id"]: f["text"] for f in r.get("facts", [])}
            origin = {v["claim"]: " / ".join(facts.get(i, "") for i in v["fact_ids"]) for v in r.get("verdicts", [])}
            wrong = {u["line"]: u["reason"] for u in r.get("unsupported", [])}
            for line in r.get("lines", []):
                sheet.writerow(["four-1", r["id"], line, origin.get(line, ""), wrong.get(line, "supported"), ""])


def agreement(labels: Path) -> str:
    """How often the judge and I both pass a CV, or both fail it. A pass is 4 or more on every rule."""
    results = read_results()
    same = total = 0
    with labels.open(encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            result = next(r for r in results[row["run"]] if r["id"] == row["case"])
            mine = min(int(row[k]) for k in result["quality"]) >= 4
            judge = min(m["mark"] for m in result["quality"].values()) >= 4
            same, total = same + (mine == judge), total + 1
    return f"The judge agrees with me on {same} of {total} CVs."


def main() -> None:
    """Read the command line."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--design", choices=["four", "one", "both"], default="four")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--cases", default="", help="practice, or IDs such as A1,B5. Empty means all 15")
    parser.add_argument("--provider", choices=["google", "cloudflare"], default="cloudflare",
                        help="where the agents run. The live app uses Cloudflare. Google's free Gemma often fails")
    parser.add_argument("--report", action="store_true", help="make the tables again, with no model call")
    parser.add_argument("--show", action="store_true", help="print every case, with no model call")
    parser.add_argument("--labels", type=Path, help="my own marks, to check the judge")
    args = parser.parse_args()
    if args.labels:
        print(agreement(args.labels))
        return
    if args.show:
        print(show_cases())
        return
    if not args.report:
        asyncio.run(run_all(["four", "one"] if args.design == "both" else [args.design], args.runs, args.cases, args.provider))
    print(write_report())


if __name__ == "__main__":
    main()
