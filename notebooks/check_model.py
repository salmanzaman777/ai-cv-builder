"""First check, before any other code: does Gemma 4 give valid replies on both hosts?

Run it from the project folder:  python -m notebooks.check_model
It sends ten made-up job ads and one recipe to each host whose key is set.
"""

import asyncio
import json
import os
import statistics
from dataclasses import replace
from pathlib import Path

from app import config
from app.agents.job_analyst import analyze_job
from app.llm import BadReply, ModelClient, ModelUnavailable

DATA = json.loads((Path(__file__).parent / "data" / "job_ads.json").read_text(encoding="utf-8"))


async def check(provider: str) -> bool:
    """Send every example to one host, two at a time, and print a small table."""
    model = ModelClient(replace(config.load_settings(), provider=provider))
    gate = asyncio.Semaphore(2)
    examples = [(ad, True) for ad in DATA["job_ads"]] + [(ad, False) for ad in DATA["not_job_ads"]]

    async def one(ad: dict, expected: bool) -> tuple[bool, float, float]:
        async with gate:
            try:
                reply = await analyze_job(model, ad["text"])
            except (BadReply, ModelUnavailable) as problem:
                print(f"  FAIL  {ad['name']:<28} {type(problem).__name__}: {problem}")
                return False, 0.0, 0.0
        job = reply.data
        good = job.is_job_ad == expected and (bool(job.needs) or not expected)
        must = sum(n.must_have for n in job.needs)
        print(
            f"  {'ok  ' if good else 'FAIL'}  {ad['name']:<28} must {must}  nice "
            f"{len(job.needs) - must}  tokens {reply.tokens_in}+{reply.tokens_out}  "
            f"{reply.seconds:.1f} s{'  repaired' if reply.repaired else ''}"
        )
        return good, reply.seconds, reply.units

    print(f"\n{provider.upper()}  model {model.settings.model_for('job_analyst')}")
    results = await asyncio.gather(*(one(ad, expected) for ad, expected in examples))
    passed = sum(good for good, _, _ in results)
    times = [seconds for _, seconds, _ in results if seconds]
    if times:
        print(f"  Middle time {statistics.median(times):.1f} s, units {sum(u for *_, u in results):.0f}")
    print(f"  {passed} of {len(results)} passed")
    return passed == len(results)


async def main() -> None:
    """Check each host whose key is in the environment."""
    if os.environ.get("CLOUDFLARE_API_TOKEN") and os.environ.get("CLOUDFLARE_ACCOUNT_ID"):
        await check("cloudflare")
    else:
        print("Cloudflare keys are not set, so I skipped it.")
    if os.environ.get("GOOGLE_API_KEY"):
        await check("google")
    else:
        print("GOOGLE_API_KEY is not set, so I skipped Google.")


if __name__ == "__main__":
    asyncio.run(main())
