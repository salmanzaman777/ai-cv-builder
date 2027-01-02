"""Sends times, tokens and the names of errors to Langfuse, never CV text.

Two barriers: the app passes the word "hidden" in place of any text, and one masking
function replaces every text field again just before a trace leaves the app.
The mask cannot reach a whole error, so a failed call sends only the error's name.
"""

import asyncio
import logging
import os
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache

log = logging.getLogger("cv.tracing")
trace_labels: ContextVar[dict] = ContextVar("trace_labels", default={})
HIDDEN = "hidden"
PRIVATE = ("input", "output", "prompt", "completion", "message")


def mask_otel_spans(*, params):
    """Replace every field that could hold text. Token counts and times stay."""
    from langfuse.types import MaskOtelSpansResult, OtelSpanPatch

    patches = {}
    for identifier, span in params.spans.items():
        private = [key for key in span.attributes
                   if any(word in key for word in PRIVATE) and "usage" not in key]
        if private:
            patches[identifier] = OtelSpanPatch(set_attributes=dict.fromkeys(private, HIDDEN))
    return MaskOtelSpansResult(span_patches=patches)


@lru_cache(maxsize=1)
def _open_client(**options):
    """One client for each copy of the program."""
    from langfuse import Langfuse

    return Langfuse(mask_otel_spans=mask_otel_spans, timeout=5, **options)


def _client():
    """The Langfuse client, or None when no keys are set. Tracing must never stop a CV."""
    if not (os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY")):
        return None
    try:
        return _open_client()
    except Exception as error:
        log.warning("tracing_off=%s", type(error).__name__)
        return None


@contextmanager
def traced_call(agent: str, model: str):
    """Record one model call. Yields a function that takes the token counts."""
    client = _client()
    if client is None:
        yield lambda **_: None
        return
    from langfuse import propagate_attributes

    labels = trace_labels.get()
    path = labels.get("path", "none")
    failed = None
    with (
        propagate_attributes(session_id=labels.get("session", "none"), tags=[f"path-{path}"],
                             trace_name=labels.get("action", "call")),
        client.start_as_current_observation(
            name=agent, as_type="generation", model=model, input=HIDDEN, output=HIDDEN,
            metadata={"path": path}) as call,
    ):
        try:
            yield call.update
        except Exception as error:  # the AI host may repeat the CV in its error, so send only names
            failed = error
            names = [type(e).__name__ for e in (error, error.__cause__) if e]
            call.update(level="ERROR", metadata={"error": ", ".join(names)})
    if failed:  # raised out here, because Langfuse saves every error that it sees in full
        raise failed


async def flush() -> None:
    """Send what is waiting, for at most 3 seconds, before the host pauses the program."""
    client = _client()
    if client is not None:
        try:
            await asyncio.wait_for(asyncio.to_thread(client.flush), timeout=3)
        except Exception as error:
            log.warning("flush_failed=%s", type(error).__name__)
