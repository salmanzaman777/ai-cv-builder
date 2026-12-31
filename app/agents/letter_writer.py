"""Agent 5, only when asked. Writes a cover letter from the same confirmed facts as the CV."""

from app.agents.interviewer import fact_lines, today
from app.llm import ModelClient, Reply, as_material
from app.schemas import Fact, JobProfile, LetterDraft, Match

NAME = "letter_writer"
PROMPT = "letter_writer.v1"


async def write_letter(
    model: ModelClient, job: JobProfile, matches: list[Match], facts: list[Fact],
    failed: list[dict] | None = None,
) -> Reply[LetterDraft]:
    """Write a first draft, or new versions of the sentences that failed."""
    needs = "\n".join(
        f"{m.id} {m.need} ({'must' if m.must_have else 'nice'}, {m.status}: {', '.join(m.fact_ids) or 'no facts'})"
        for m in matches
    )
    material = f"JOB: {job.role}. Duties: {'; '.join(job.duties)}\n{today()}\nNEEDS:\n{needs}\nFACTS:\n{fact_lines(facts)}"
    if failed:
        lines = "\n".join(
            f"{n}. [paragraph {f['line']['paragraph']}, about {f['line']['about']}] \"{f['line']['text']}\" Reason: {f['reason']}"
            for n, f in enumerate(failed, 1)
        )
        material += f"\nFAILED_LINES:\n{lines}"
    return await model.ask(NAME, PROMPT, as_material("MATERIAL", material), LetterDraft, temperature=0.5)
