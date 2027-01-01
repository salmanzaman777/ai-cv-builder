"""Agent 4. Judges each CV line beside the facts it names. It never sees the job."""

from app.facts import in_words
from app.llm import ModelClient, Reply, as_material
from app.schemas import Claim, Fact, Verdicts

NAME = "fact_checker"
PROMPT = "fact_checker.v3"


def _place(fact: Fact, facts: dict[str, Fact]) -> str:
    """The job of a duty, so that a line about two jobs cannot mix them up unseen."""
    return f" (at: {facts[fact.under].text})" if fact.under in facts else ""


async def check_lines(
    model: ModelClient, claims: list[Claim], facts: dict[str, Fact]
) -> Reply[Verdicts]:
    """Ask for one verdict on each line. The job description is left out on purpose."""
    blocks = []
    for number, claim in enumerate(claims, 1):
        ids = list(dict.fromkeys([*claim.fact_ids, *([claim.under] if claim.under else [])]))
        said = "\n  ".join(in_words(facts[i]) + ("" if claim.under else _place(facts[i], facts)) for i in ids if i in facts)
        blocks.append(f'LINE {number}: "{claim.text}"\n  Facts: {said}')
    return await model.ask(
        NAME, PROMPT, as_material("MATERIAL", "\n".join(blocks)), Verdicts, temperature=0.0
    )
