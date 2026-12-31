"""Agent 1. Reads the job description and lists what the employer wants."""

from app.llm import ModelClient, Reply, as_material
from app.schemas import JobProfile

NAME = "job_analyst"
PROMPT = "job_analyst.v1"


async def analyze_job(model: ModelClient, job_text: str) -> Reply[JobProfile]:
    """Turn a job description into a JobProfile, or say that it is not one."""
    reply = await model.ask(
        NAME, PROMPT, as_material("JOB_TEXT", job_text), JobProfile, temperature=0.0
    )
    reply.data = _tidy(reply.data)
    return reply


def _tidy(job: JobProfile) -> JobProfile:
    """Drop repeated needs and put must-haves first. A job ad with no needs is still a job ad."""
    seen: set[str] = set()
    needs = []
    for need in sorted(job.needs, key=lambda n: not n.must_have):
        key = need.name.casefold()
        if key not in seen:
            seen.add(key)
            needs.append(need)
    return job.model_copy(update={"needs": needs})
