"""The simulated candidate. It answers the interviewer from a hidden fact sheet and nothing else."""

from pydantic import BaseModel, Field

from app.llm import ModelClient, as_material


class CandidateReply(BaseModel):
    """One answer and the facts behind it."""

    answer: str = Field(min_length=1, max_length=2000)
    used: list[str] = Field(default_factory=list)
    vague: list[str] = Field(default_factory=list)
    already_answered: bool = False


class SimulatedCandidate:
    """Part of the tests, not one of the four agents. The Interviewer never sees its sheet."""

    def __init__(self, model: ModelClient, case: dict):
        self.model, self.case = model, case
        self.vague: set[str] = set()
        self.given: set[str] = set()
        self.questions: list[str] = []
        self.repeated = self.empty = 0

    async def answer(self, question: str) -> str:
        """Answer one question and keep count of what was asked."""
        sheet = "\n".join(
            f"{f['id']} {f['fact']}" + (f" (VAGUE FIRST: {f['vague_first']})" if "vague_first" in f else "")
            for f in self.case["sheet"])
        material = as_material(
            "MATERIAL",
            f"FACT_SHEET:\n{sheet}\n"
            + (f"MY_CV:\n{self.case['cv']}\n" if self.case["path"] == "B" else "")
            + f"ALREADY_VAGUE: {', '.join(sorted(self.vague)) or 'none'}\n"
            "EARLIER_QUESTIONS:\n" + ("\n".join(self.questions) or "none") + f"\nQUESTION: {question}")
        reply = (await self.model.ask("candidate", "candidate.v1", material, CandidateReply, temperature=0.0)).data
        known = {f["id"] for f in self.case["sheet"]}
        self.vague |= set(reply.vague) & known
        self.given |= set(reply.used) & known
        self.repeated += reply.already_answered
        self.empty += not (reply.used or reply.vague) and "don't have" in reply.answer.lower()
        self.questions.append(question)
        return reply.answer

    def measures(self) -> dict:
        """How well the interview found what the person had to tell."""
        useful = {f["id"] for f in self.case["sheet"] if f["useful"]}
        return {
            "questions": len(self.questions), "useful_facts": len(useful),
            "found": len(useful & self.given), "repeated": self.repeated, "answered_no": self.empty}
