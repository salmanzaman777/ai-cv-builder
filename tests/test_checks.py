"""The code check that every line must pass before any model judges it."""

import pytest

from app import schemas as sc
from app.guardrails import check_about_job, check_claim, leaks_secret
from tests.samples import FACTS, JOB, JOB_TEXT, line


@pytest.mark.parametrize("text", [
    "Led a team of eight that moved the billing system to Azure in 2023.",
    "Moved the billing system to Azure with 8 people at Example Telecom."])
def test_true_lines_pass_the_code_check(text):
    assert check_claim(line(text), FACTS, JOB) == ""


@pytest.mark.parametrize("claim, problem", [
    (line("Moved billing to Azure and saved 30% in hosting costs."), "30%"),
    (line("Moved billing to Microsoft Azure."), "microsoft"),
    (line("Moved billing to Azure and aws."), "AWS"),
    (line("Led a team of 8.", under="F2"), "wrong job"),
    (line("Led a team of 8.", under=""), "which job"),
    (line("Led a team of 8.", ids=["F99"]), "does not exist"),
    (line("Young leader of a team of 8."), "personal")])
def test_false_lines_are_refused(claim, problem):
    assert problem in check_claim(claim, FACTS, JOB)


def test_a_line_must_name_a_fact():
    with pytest.raises(ValueError):
        sc.Claim(section="skills", text="AWS", fact_ids=[])


def test_markers_and_keys_are_caught():
    from app.llm import PROMPTS
    prompts = list(PROMPTS.glob("*.md"))
    assert len(prompts) >= 7 and all(leaks_secret(p.read_text()) for p in prompts)
    assert not leaks_secret("Led a team of 8")


@pytest.mark.parametrize("text, fine", [
    ("Moving systems to the cloud is central to this role.", True), ("Reporting to the CTO each month is part of the work.", True),
    ("I know this role needs cloud migration.", False), ("Your team needs me.", False),
    ("The role needs 12 years of work.", False), ("The role needs Kubernetes and Terraform.", False),
    ("The job suits a young lady.", False), ("word " * 31, False)])
def test_sentences_about_the_job_stay_with_the_job(text, fine):
    assert (check_about_job(text, JOB_TEXT) == "") == fine
