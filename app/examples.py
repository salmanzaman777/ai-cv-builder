"""Example replies for the API page. A made-up person, the same shapes as the real replies."""

SESSION = "Zk3v9Qm2T7hXc1LrB8nW5yPd"
QUESTION = {
    "number": 4, "of_up_to": 12, "note": "",
    "text": "Did that move change anything you could measure, such as speed or downtime?",
    "why": "The job wants results, not only duties."}
FACT = {
    "id": "F7", "kind": "duty", "text": "I led a team of 8 and we moved the billing system to Azure in 2023",
    "fixed": {}, "under": "F1", "source": "answer", "where": "Question 3",
    "quote": "I led a team of 8 and we moved the billing system to Azure in 2023", "confirmed": True, "contradicts": ""}
VIEW = {
    "id": SESSION, "path": "A", "stage": "interview", "role": "Cloud Operations Manager", "question": QUESTION,
    "open_topics": 5,
    "chat": [{"question": "Have you moved a system to the cloud?", "why": "The job asks for this.",
              "answer": "Yes. I led a team of 8 and we moved the billing system to Azure in 2023.", "saved": ["F7"]}],
    "gap_analysis": [{"id": "N1", "need": "Cloud migration", "must_have": True, "status": "matched",
                      "fact_ids": ["F7"], "worth_asking": False, "reason": "Shown in an answer."}],
    "weak_match": False, "facts": [FACT], "contact": {"name": "Sana Sample"},
    "report": None, "document": None, "letter": None}


def _score(total: int, must: int, sections: int, length: int, layout: int, matched: list[str], missing: list[str]) -> dict:
    return {"total": total, "parts": {"must_haves": must, "nice_to_haves": 10, "sections": sections, "length": length, "format": layout},
            "out_of": {"must_haves": 60, "nice_to_haves": 20, "sections": 10, "length": 5, "format": 5},
            "matched": matched, "missing": missing}


REPORT = {
    "removed": [], "pages": 2, "shortened": 0, "weak_match": False, "must_matched": 4, "must_total": 5,
    "score_before": _score(42, 24, 8, 0, 0, ["Cloud migration", "Lead a team"], ["AWS", "Own a budget"]),
    "score_after": _score(78, 48, 10, 5, 5, ["Cloud migration", "Lead a team", "AWS", "Own a budget"], ["Security clearance"]),
    "changes": [{"type": "Reworded", "old": "In charge of a team of 8 who moved billing to Azure, 2023.",
                 "new": "Led a team of 8 that moved the billing system to Azure in 2023.",
                 "why": "The job asks for: Cloud migration."}],
    "side_by_side": [{"section": "Experience", "under": "Operations manager, Example Telecom (2020 to 2024)", "kind": "changed",
                      "old": [{"text": "In charge of", "mark": "removed"}, {"text": "a team of 8", "mark": "same"}],
                      "new": [{"text": "Led", "mark": "added"}, {"text": "a team of 8", "mark": "same"}],
                      "why": "The job asks for: Lead a team.", "source": ""}]}
DOCUMENT = {"name": "Sana Sample", "contact": ["sana@example.com"], "sections": [
    {"title": "Summary", "entries": [{"heading": "", "dates": "", "lines": ["Operations manager with telecom experience."]}]}]}
LETTER = {"paragraphs": ["Dear Hiring Manager,", "I am applying for the Cloud Operations Manager position."], "removed": []}
TOKEN = {"access_token": "eyJhbGciOi...", "token_type": "bearer", "guest": True}
LISTED = {"id": SESSION, "path": "B", "created_at": "2026-12-31T09:00:00+00:00", "role": "Cloud Operations Manager",
          "stage": "done", "score": 78}
DONE = VIEW | {"path": "B", "stage": "done", "question": None, "open_topics": 0, "report": REPORT,
               "document": DOCUMENT, "letter": LETTER}
ACTIVITY = {
    "stage": "done",
    "steps": [{"who": "Fact-Checker", "said": "Refused 1 of 12 lines", "agent": True, "at": 1798700000.0, "seconds": 3.1,
               "tokens_in": 1900, "tokens_out": 420, "units": 28.7, "repaired": False}],
    "verdicts": [{"claim": "Azure-certified leader of cloud programs.", "fact_ids": ["F7"], "supported": False,
                  "reason": "No certificate is mentioned.", "by": "fact_checker", "attempt": 1}],
    "letter_verdicts": []}


def success(code: int, words: str, example) -> dict:
    """One example reply for the API page."""
    return {code: {"description": words, "content": {"application/json": {"example": example}}}}
