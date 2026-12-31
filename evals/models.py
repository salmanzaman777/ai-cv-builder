"""The model clients that the evaluation uses: a paced one, and the single agent."""

import asyncio
import time
from collections import deque
from dataclasses import replace

from openai import AsyncOpenAI

from app import config
from app.llm import PROMPTS, ModelClient, load_prompt

JUDGE_MODEL = "gemini-3.5-flash-lite"
TOKENS_PER_MINUTE = {"google": 15_000, "cloudflare": 10**9}  # a little under the free limit
KEPT_EXCHANGES = 4


class Pace:
    """Waits so that no minute holds more input tokens than the free plan allows."""

    def __init__(self, tokens_per_minute: int):
        self.limit, self.sent, self.turn = tokens_per_minute, deque(), asyncio.Lock()

    async def wait(self, tokens: int) -> None:
        """Return when there is room for this many tokens."""
        async with self.turn:
            while True:
                now = time.monotonic()
                while self.sent and now - self.sent[0][0] > 60:
                    self.sent.popleft()
                used = sum(n for _, n in self.sent)
                if not self.sent or used + tokens <= self.limit:
                    self.sent.append((now, tokens))
                    return
                await asyncio.sleep(60.5 - (now - self.sent[0][0]))


class PacedModel(ModelClient):
    """The same client as the live app, slowed down to stay inside the free limits."""

    def __init__(self, settings: config.Settings, pace: Pace):
        super().__init__(settings)
        self.pace = pace
        self._client = AsyncOpenAI(
            base_url=settings.base_url, api_key=settings.api_key or "missing",
            timeout=config.MODEL_TIMEOUT, max_retries=6)

    async def _send(self, agent, messages, temperature, max_tokens):
        await self.pace.wait(sum(len(m["content"]) for m in messages) // 4)
        return await super()._send(agent, messages, temperature, max_tokens)


def newest_prompts() -> list[str]:
    """The prompt versions in use, such as writer.v3. Older versions stay in the folder as history."""
    newest: dict[str, int] = {}
    for file in PROMPTS.glob("*.md"):
        name, version = file.stem.rsplit(".v", 1)
        newest[name] = max(newest.get(name, 0), int(version))
    return [f"{name}.v{version}" for name, version in sorted(newest.items())]


class SingleAgent(PacedModel):
    """The baseline: one agent with the same model, prompts, code checks and limits.

    It holds all the instructions at once and remembers its last few replies. So it
    checks lines that it knows it wrote. That is the one thing the four agents avoid.
    Use a new object for each CV.
    """

    def __init__(self, settings: config.Settings, pace: Pace):
        super().__init__(settings, pace)
        self.memory: list[dict] = []

    def _messages(self, prompt: str, material: str) -> list[dict]:
        everything = "\n\n".join(
            f"# JOB {name}\n{load_prompt(name)}" for name in newest_prompts())
        return [
            {"role": "system", "content": "You are one agent and you do every job below yourself. "
             "Each message names the job to do now.\n\n" + everything},
            *self.memory[-2 * KEPT_EXCHANGES:],
            {"role": "user", "content": f"JOB NOW: {prompt}\n{material}"},
        ]

    async def ask(self, agent, prompt, material, shape, temperature=0.2, max_tokens=3000):
        """Ask, then remember the exchange."""
        reply = await super().ask(agent, prompt, material, shape, temperature, max_tokens)
        self.memory += [{"role": "user", "content": f"JOB NOW: {prompt}\n{material}"},
                        {"role": "assistant", "content": reply.data.model_dump_json()}]
        return reply


def judge_settings() -> config.Settings:
    """The judge and the simulated candidate run on another model than the agents, on Google."""
    names = dict.fromkeys(("judge", "candidate"), JUDGE_MODEL)
    return replace(config.load_settings(), provider="google", models=names)
