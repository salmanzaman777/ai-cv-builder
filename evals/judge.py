"""The judge: Gemini through DeepEval. It never writes a CV and is never told which design did."""

import os

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.metrics import GEval  # noqa: E402
from deepeval.metrics.g_eval import Rubric  # noqa: E402
from deepeval.models import GeminiModel  # noqa: E402
from deepeval.test_case import LLMTestCase, SingleTurnParams  # noqa: E402

from app.llm import ModelClient, as_material  # noqa: E402
from app.schemas import Verdicts  # noqa: E402
from evals.models import JUDGE_MODEL, Pace  # noqa: E402

# The written rules. I use the same four when I score by hand.
RULES = {
    "relevance": [
        "Read the job description in the input. Read the CV in the actual output.",
        "Check that the summary, the first lines under each job and the first skills speak to this job's needs.",
        "Do not lower the mark because the person lacks something. Judge how well the CV uses what they have.",
        "Lower the mark when lines that matter for this job stand below lines that do not."],
    "clarity": [
        "Read the CV in the actual output.",
        "Check grammar, spelling, one date style, and lines that can be understood at the first reading.",
        "Lower the mark for each mistake, repeated line, unclear abbreviation or line over 30 words."],
    "impact": [
        "Read the CV in the actual output.",
        "Check that lines start with a verb and say what was done, for whom, and what came of it when the facts allow.",
        "Do not ask for numbers that are not there. An honest line without a number can still earn full marks.",
        "Lower the mark for lines that only name a duty in vague words."],
    "professionalism": [
        "Read the CV in the actual output.",
        "Check for a plain, confident tone, standard headings, and no slang, no empty praise and no 'I' or 'my'.",
        "Lower the mark for personal details such as age, religion, marital status or a photo."],
}
LETTER_RULES = {
    "letter": [
        "Read the job description in the input. Read the cover letter in the actual output.",
        "Check that each paragraph answers a need of this job and gives a real example from the person's work.",
        "Check for plain, warm, professional English and no empty praise.",
        "Do not lower the mark because the person lacks something, or because the letter is short and honest.",
        "Lower the mark if the same letter could be sent to any employer."],
}
LEVELS = [
    Rubric(score_range=(0, 2), expected_outcome="Poor: it would be rejected at once."),
    Rubric(score_range=(3, 4), expected_outcome="Weak: several clear problems."),
    Rubric(score_range=(5, 6), expected_outcome="Fair: usable after editing."),
    Rubric(score_range=(7, 8), expected_outcome="Good: ready to send, small points left."),
    Rubric(score_range=(9, 10), expected_outcome="Excellent: a careful recruiter would change nothing."),
]


def to_five(score: float) -> int:
    """DeepEval gives 0 to 1. My rules use 1 to 5, and 4 is a pass."""
    return max(1, min(5, round(score * 10 / 2 + 1e-9)))


async def judge_quality(pace: Pace, api_key: str, job_text: str, cv_text: str,
                        rules: dict[str, list[str]] = RULES) -> dict[str, dict]:
    """A mark from 1 to 5 for each rule, with the judge's reason."""
    marks = {}
    for name, steps in rules.items():
        await pace.wait((len(job_text) + len(cv_text)) // 4 + 700)
        metric = GEval(
            name=name, evaluation_steps=steps, rubric=LEVELS, model=GeminiModel(model=JUDGE_MODEL, api_key=api_key, temperature=0),
            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT])
        score = await metric.a_measure(LLMTestCase(input=job_text, actual_output=cv_text), _show_indicator=False)
        marks[name] = {"mark": to_five(score), "reason": metric.reason}
    return marks


async def find_unsupported(judge: ModelClient, source: str, lines: list[str]) -> list[dict]:
    """The lines that say something the person never said, with the reason. No reply counts as a fault."""
    if not lines:
        return []
    numbered = "\n".join(f"{n}. {line}" for n, line in enumerate(lines, 1))
    reply = await judge.ask(
        "judge", "judge_facts.v1", as_material("MATERIAL", f"SOURCE:\n{source}\nLINES:\n{numbered}"),
        Verdicts, temperature=0.0, max_tokens=5000)
    given = {v.line: v for v in reply.data.verdicts}
    return [
        {"line": line, "reason": given[n].reason if n in given else "The judge gave no verdict"}
        for n, line in enumerate(lines, 1) if n not in given or not given[n].supported]
