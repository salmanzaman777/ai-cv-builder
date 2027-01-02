"""What leaves the app for Langfuse, and what stays out of the log."""

import logging

from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app import tracing


def test_the_log_does_not_show_the_ai_address():
    """It holds my Cloudflare account number. The OpenAI client logs it under the name of its web library."""
    from openai import _base_client

    import app.main  # noqa: F401  sets up the log

    assert logging.getLogger(_base_client.httpx2.__name__).level == logging.WARNING


def test_a_trace_holds_numbers_and_no_cv_text(monkeypatch):
    """Even if a later change passes CV text by mistake, the mask hides it."""
    sent = InMemorySpanExporter()
    client = Langfuse(public_key="pk-test", secret_key="sk-test", span_exporter=sent,
                      tracer_provider=TracerProvider(), mask_otel_spans=tracing.mask_otel_spans)
    monkeypatch.setattr(tracing, "_client", lambda: client)
    tracing.trace_labels.set({"session": "s-123", "path": "B", "action": "answer"})
    with tracing.traced_call("writer", "gemma") as record:
        record(input="Sana Sample led a team", output="Led a team", usage_details={"input": 900, "output": 80})
    client.flush()
    spans = sent.get_finished_spans()
    assert len(spans) == 1 and spans[0].name == "writer"
    text = str(dict(spans[0].attributes))
    assert "Sana" not in text and "Led a team" not in text and "hidden" in text
    assert "900" in text and "s-123" in text and "path-B" in text
