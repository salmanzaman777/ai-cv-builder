"""The shapes that agents, code and the API pass to each other. Pydantic checks every one."""

from pydantic import BaseModel, Field

# ---------------------------------------------------------------- Agent 1: Job analyst


class Need(BaseModel):
    """One thing the employer asks for."""

    name: str = Field(min_length=2, max_length=120)
    must_have: bool
    search_words: list[str] = Field(
        min_length=1, max_length=6, description="Words that would show this need in a CV"
    )


class JobProfile(BaseModel):
    """What the Job analyst hands to everyone else."""

    is_job_ad: bool
    role: str = ""
    company: str = ""
    seniority: str = ""
    duties: list[str] = Field(default_factory=list, max_length=8)
    needs: list[Need] = Field(default_factory=list, max_length=14)
    keywords: list[str] = Field(default_factory=list, max_length=15)
