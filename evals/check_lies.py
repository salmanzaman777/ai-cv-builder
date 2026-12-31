"""Plants 15 lies among 15 true lines and counts what the Fact-Checker catches.

    python -m evals.check_lies                          # Gemma 4
    python -m evals.check_lies --model @cf/openai/gpt-oss-20b

The lies are worded so that the code check lets them pass. Only the agent can catch them.
"""

import argparse
import asyncio
import json
from dataclasses import replace
from pathlib import Path

from app.agents.fact_checker import check_lines
from app.config import load_settings
from app.guardrails import check_claim
from app.llm import ModelClient
from app.schemas import Claim, Fact, JobProfile

LINES = json.loads((Path(__file__).parent / "planted_lines.json").read_text(encoding="utf-8"))


def build() -> tuple[dict[str, Fact], list[Claim], list[bool]]:
    """The facts, the 30 lines and which of them are true. Lies and truths take turns."""
    facts = {
        f"F{n}": Fact(id=f"F{n}", kind="other", text=text, source="answer", where="Test", quote=text, confirmed=True)
        for n, text in enumerate(LINES["facts"], 1)}
    claims = [Claim(section="projects", text=row["text"], fact_ids=[f"F{row['fact']}"]) for row in LINES["lines"]]
    return facts, claims, [row["true"] for row in LINES["lines"]]


async def main(model_name: str) -> None:
    """Check ten lines at a time, as a real CV would, and print the score."""
    settings = load_settings()
    if model_name:
        settings = replace(settings, models={"fact_checker": model_name})
    facts, claims, truth = build()
    assert not any(check_claim(c, facts, JobProfile(is_job_ad=True)) for c in claims), "code caught one already"
    model, caught, wrongly, repaired = ModelClient(settings), 0, 0, 0
    for start in range(0, len(claims), 10):
        part = claims[start : start + 10]
        reply = await check_lines(model, part, facts)
        repaired += reply.repaired
        given = {v.line: v for v in reply.data.verdicts}
        for n, claim in enumerate(part, 1):
            said, true = bool(given.get(n) and given[n].supported), truth[start + n - 1]
            caught += not true and not said
            wrongly += true and not said
            if said != true:
                print("WRONG", claim.text, "|", given[n].reason if n in given else "no verdict")
    print(f"{settings.model_for('fact_checker')}: lies caught {caught} of {truth.count(False)}, "
          f"true lines refused {wrongly} of {truth.count(True)}, repairs {repaired}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="")
    asyncio.run(main(parser.parse_args().model))
