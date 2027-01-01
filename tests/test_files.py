"""The PDF and Word files, the score and the marked words."""

import io

import docx
import pytest
from pypdf import PdfReader

from app import schemas as sc
from app.rendering.document import CvDocument, Entry, Letter, Section, build_document, show_date
from app.rendering.pdf import count_pages, make_letter_pdf, make_pdf
from app.rendering.templates import LOOKS
from app.rendering.word import make_docx, make_letter_docx
from app.scoring.ats import score, shows
from app.scoring.side_by_side import mark_words
from tests.samples import FACTS, line, need


@pytest.mark.parametrize("given, shown", [
    ("March 2016", "Mar 2016"), ("03/2016", "Mar 2016"), ("2016-03", "Mar 2016"), ("Sept. 2016", "Sep 2016"),
    ("2016", "2016"), ("to date", "Present"), ("around 2018", "around 2018"), ("01/03/2016", "01/03/2016"),
    ("Marketing 2016", "Marketing 2016"), ("13/2016", "13/2016")])
def test_dates_print_in_one_style_and_never_change(given, shown):
    assert show_date(given) == shown


def test_both_files_open_and_hold_the_same_lines():
    draft = [sc.Claim(section="summary", text="Operations manager.", fact_ids=["F1"]), line("Led a team of 8 – and “moved” billing."),
             sc.Claim(section="skills", text="Azure", fact_ids=["F9"])]
    cv = build_document(draft, list(FACTS.values()), {"name": "Łukasz Żółć", "email": "l@example.com"})
    pdf = PdfReader(io.BytesIO(make_pdf(cv)))
    pdf_text = " ".join(" ".join(p.extract_text() for p in pdf.pages).split())
    word = docx.Document(io.BytesIO(make_docx(cv)))
    word_text = " ".join(p.text for p in word.paragraphs)
    for part in cv.text().splitlines():
        if "|" not in part:
            assert " ".join(part.split()) in pdf_text or all(w in pdf_text for w in part.split()), part
    for heading in ("Summary", "Experience", "Education", "Skills", "Łukasz Żółć", "Şişli", "Łódź"):
        assert heading in pdf_text and heading in word_text
    assert not word.tables


@pytest.mark.parametrize("name, line, shown", [
    ("recruitment", "Recruitment, Labour law", True), ("owning a marketing budget", "Own a yearly marketing budget of PKR 18 million.", True),
    ("experience in manufacturing", "HR professional with eight years in manufacturing and retail.", True),
    ("leading a team", "Part of a team\nLead the yearly review", False),  # two lines are two things
    ("five years in marketing", "Two years in marketing", False), ("experience in education", "Education", False),
    ("good experience", "Good experience", False)])
def test_a_need_is_found_by_its_own_words_too(name, line, shown):
    """Seen in the evaluation: "recruitment" was called missing, although it stood in the CV twice."""
    assert shows(need(name, True, "zzz"), line) == shown


def test_score_matches_the_example_in_my_plan():
    """Page 9 of the plan: 42 before and 78 after."""
    needs = [sc.Need(name=n, must_have=m, search_words=[w]) for n, m, w in [
        ("Lead", True, "team of"), ("Cloud", True, "azure"), ("Budget", True, "budget"), ("AWS", True, "aws"),
        ("Clearance", True, "clearance"), ("Power BI", False, "power bi"), ("Arabic", False, "arabic")]]
    job = sc.JobProfile(is_job_ad=True, needs=needs)
    old = "Experience\nteam of 8, Azure\nEducation\nSkills\nPower BI"
    new = "Summary\n" + old + "\nbudget, AWS"
    assert score(job, old, pages=3, simple_layout=False, has_contact=True)["total"] == 42
    assert score(job, new, pages=2, simple_layout=True, has_contact=True)["total"] == 78
    assert score(job, new + " aws aws aws", pages=2, simple_layout=True, has_contact=True)["total"] == 78


CV = CvDocument(name="Łukasz Żółć", contact=["l@example.com", "Kraków"], sections=[
    Section(title="Summary", entries=[Entry(lines=["Operations manager with telecom experience."])]),
    Section(title="Experience", entries=[Entry(heading="Operations manager, Example Telecom", dates="2020 – 2024",
                                               lines=["Led a team of 8 – and moved “billing” to Azure."])]),
    Section(title="Education", entries=[Entry(heading="BSc Physics", dates="2015")]),
    Section(title="Skills", entries=[Entry(lines=["Azure, Excel"])])])


def words(data: bytes, kind: str) -> list[str]:
    if kind == "pdf":
        text = " ".join(page.extract_text() for page in PdfReader(io.BytesIO(data)).pages)
    else:
        text = " ".join(p.text for p in docx.Document(io.BytesIO(data)).paragraphs)
    return sorted(text.casefold().replace("•", " ").split())


@pytest.mark.parametrize("template", LOOKS)
def test_every_design_holds_the_same_words_and_no_tables(template):
    assert words(make_pdf(CV, template), "pdf") == words(make_docx(CV, template), "docx") == words(make_pdf(CV), "pdf")
    file = docx.Document(io.BytesIO(make_docx(CV, template)))
    assert not file.tables and not file.inline_shapes
    assert not any(p.text for s in file.sections for p in s.header.paragraphs)


@pytest.mark.parametrize("template", LOOKS)
def test_hiring_software_reads_each_line_of_the_pdf_by_itself(template):
    lines = [" ".join(line.split()) for line in PdfReader(io.BytesIO(make_pdf(CV, template))).pages[0].extract_text().splitlines()]
    assert lines[:2] == ["Łukasz Żółć", "l@example.com | Kraków"]
    assert "• Led a team of 8 – and moved “billing” to Azure." in lines


@pytest.mark.parametrize("template", LOOKS)
def test_the_letter_fits_one_page_in_every_design(template):
    letter = Letter(name="Łukasz Żółć", contact=["l@example.com"], role="Analyst", company="Northwind", body=["A true sentence. " * 30] * 3)
    pdf = make_letter_pdf(letter, template)
    assert count_pages(pdf) == 1 and words(pdf, "pdf") == words(make_letter_docx(letter, template), "docx")


def test_the_letter_names_no_role_that_the_ad_does_not():
    assert Letter(name="A").paragraphs()[1] == "I am applying for this position."


def test_changed_words_are_marked():
    old, new = mark_words("In charge of a team of 8", "Led a team of 8.")
    assert old == [{"text": "In charge of", "mark": "removed"}, {"text": "a team of 8", "mark": "same"}]
    assert new == [{"text": "Led", "mark": "added"}, {"text": "a team of 8.", "mark": "same"}]
