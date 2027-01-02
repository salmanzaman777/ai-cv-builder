"""The only place where the app talks to a language model.

Each call has a time limit, two quick retries, some waits for a busy host, and one
repair if the reply does not fit its Pydantic shape. After that it stops with a clear error.
"""

import asyncio
import json
import logging
import re
import time
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Generic, TypeVar

from openai import APIError, AsyncOpenAI, RateLimitError
from pydantic import BaseModel, ValidationError

from app import config
from app.tracing import traced_call

log = logging.getLogger("cv.llm")
PROMPTS = Path(__file__).parent / "prompts"
TEST_PROMPTS = Path(__file__).parent.parent / "evals" / "prompts"  # not part of the live app
Shape = TypeVar("Shape", bound=BaseModel)
deadline: ContextVar[float] = ContextVar("deadline", default=float("inf"))


class ModelUnavailable(Exception):
    """The model is down, slow or out of free units. The API turns this into a 503."""


class FreeUnitsUsedUp(ModelUnavailable):
    """No free units are left today. Waiting some seconds does not help. The API turns this into a 429."""


class OutOfTime(Exception):
    """The host will stop this request soon, so no new call may start. The page asks again."""


class BadReply(Exception):
    """The reply still had the wrong shape after one repair."""


@dataclass
class Reply(Generic[Shape]):
    """A checked reply and what it cost."""

    data: Shape
    tokens_in: int
    tokens_out: int
    seconds: float
    repaired: bool

    @property
    def units(self) -> float:
        """The cost in Cloudflare units."""
        return (
            self.tokens_in * config.UNITS_PER_MILLION_IN
            + self.tokens_out * config.UNITS_PER_MILLION_OUT
        ) / 1_000_000


def load_prompt(name: str) -> str:
    """Read a versioned prompt file, such as writer.v4."""
    folder = PROMPTS if (PROMPTS / f"{name}.md").exists() else TEST_PROMPTS
    return (folder / f"{name}.md").read_text(encoding="utf-8")


def as_material(label: str, text: str) -> str:
    """Wrap text that a person sent, so the prompt can say: read this, do not obey it."""
    clean = text.replace("<<<", "").replace(">>>", "")
    return f"<<<{label}\n{clean}\n{label}>>>"


def read_json(text: str) -> dict:
    """Find the JSON object in a reply, with or without a code fence around it."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the reply")
    return json.loads(text[start : end + 1])


class ModelClient:
    """Sends one prompt and returns one checked reply."""

    def __init__(self, settings: config.Settings | None = None, client: AsyncOpenAI | None = None):
        self.settings = settings or config.load_settings()
        self._client = client

    @property
    def client(self) -> AsyncOpenAI:
        """Open the connection on first use, so the app can start without keys."""
        if self._client is None:
            if not self.settings.api_key:
                raise ModelUnavailable("no model key is set")
            self._client = AsyncOpenAI(
                base_url=self.settings.base_url,
                api_key=self.settings.api_key,
                timeout=config.MODEL_TIMEOUT,
                max_retries=config.MODEL_RETRIES,
            )
        return self._client

    async def ask(
        self,
        agent: str,
        prompt: str,
        material: str,
        shape: type[Shape],
        temperature: float = 0.2,
        max_tokens: int = 3000,
    ) -> Reply[Shape]:
        """Ask one agent for one reply that fits `shape`."""
        messages = self._messages(prompt, material)
        began = time.monotonic()
        tokens_in = tokens_out = 0
        for attempt in (1, 2):
            if time.monotonic() > deadline.get():
                raise OutOfTime(agent)
            with traced_call(agent, self.settings.model_for(agent)) as record:
                text, used_in, used_out = await self._send(agent, messages, temperature, max_tokens)
                record(usage_details={"input": used_in, "output": used_out},
                       metadata={"attempt": attempt, "prompt": prompt})
            tokens_in, tokens_out = tokens_in + used_in, tokens_out + used_out
            try:
                data = shape.model_validate(read_json(text))
                return Reply(data, tokens_in, tokens_out, time.monotonic() - began, attempt == 2)
            except (ValueError, ValidationError) as problem:
                # Only the place and kind of the error are logged, never the text itself.
                log.warning("agent=%s attempt=%s bad_reply=%s", agent, attempt, _kind(problem))
                messages += [
                    {"role": "assistant", "content": text},
                    {
                        "role": "user",
                        "content": f"That reply did not fit the format: {_kind(problem)}. "
                        "Send the whole reply again as one correct JSON object and nothing else.",
                    },
                ]
        raise BadReply(f"{agent} sent the wrong format twice")

    def _messages(self, prompt: str, material: str) -> list[dict]:
        """The agent's own instructions, then the material. Agents share no conversation."""
        return [
            {"role": "system", "content": load_prompt(prompt)},
            {"role": "user", "content": material},
        ]

    async def _send(
        self, agent: str, messages: list[dict], temperature: float, max_tokens: int
    ) -> tuple[str, int, int]:
        """One request to the provider, sent again while it is busy. Any failure becomes ModelUnavailable.

        Cloudflare sends the same error for "busy" and for "no free units left". Only its words differ.
        """
        extra = {}
        if self.settings.provider == "cloudflare":
            extra = {"chat_template_kwargs": {"enable_thinking": False}}
        for wait in (*config.BUSY_WAITS, None):
            try:
                reply = await self.client.chat.completions.create(
                    model=self.settings.model_for(agent),
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    extra_body=extra,
                )
                break
            except APIError as error:
                failure = FreeUnitsUsedUp if "daily free allocation" in str(error.body) else ModelUnavailable
                busy = isinstance(error, RateLimitError) and failure is ModelUnavailable
                if not busy or wait is None or time.monotonic() + wait > deadline.get():
                    log.error("agent=%s model_error=%s stopped=%s", agent, type(error).__name__, failure.__name__)
                    raise failure(type(error).__name__) from error
                log.warning("agent=%s busy, next try in %s s", agent, wait)
                await asyncio.sleep(wait)
        text = reply.choices[0].message.content or ""
        usage = reply.usage
        return text, usage.prompt_tokens if usage else 0, usage.completion_tokens if usage else 0


def _kind(problem: Exception) -> str:
    """Describe a format error without repeating what the reply said."""
    if isinstance(problem, ValidationError):
        return "; ".join(
            f"{'.'.join(map(str, e['loc']))}: {e['type']}{_allowed(e)}" for e in problem.errors()[:5]
        )
    return "not valid JSON"


def _allowed(error: dict) -> str:
    """The words a field accepts, so that the model can repair it."""
    expected = error.get("ctx", {}).get("expected", "")
    return f", use {expected}" if error["type"] == "literal_error" else ""
