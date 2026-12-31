"""Agent 3. Writes the CV lines from confirmed facts, and names the facts behind each line."""

from app.agents.interviewer import fact_lines, today
from app.llm import ModelClient, Reply, as_material
from app.schemas import Draft, Fact, JobProfile, Match

NAME = "writer"
PROMPT = "writer.v4"


async def write_lines(
    model: ModelClient, job: JobProfile, matches: list[Match], facts: list[Fact],
    failed: list[dict] | None = None,
) -> Reply[Draft]:
    """Write a first draft, or new versions of the lines that failed."""
    needs = "\n".join(
        f"{m.id} {m.need} ({'must' if m.must_have else 'nice'}, {m.status}: "
        f"{', '.join(m.fact_ids) or 'no facts'})"
        for m in matches
    )
    material = (
        f"ROLE: {job.role}\nDUTIES: {'; '.join(job.duties)}\nKEYWORDS: {', '.join(job.keywords)}\n"
        f"{today()}\nNEEDS:\n{needs}\nFACTS:\n{fact_lines(facts)}"
    )
    if failed:
        lines = "\n".join(
            f"{n}. [{f['claim']['section']}, under {f['claim']['under'] or 'none'}] "
            f"\"{f['claim']['text']}\" Reason: {f['reason']}"
            for n, f in enumerate(failed, 1)
        )
        material += f"\nFAILED_LINES:\n{lines}"
    return await model.ask(
        NAME, PROMPT, as_material("MATERIAL", material), Draft, temperature=0.4, max_tokens=5000
    )
