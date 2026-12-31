"""A stand-in model with fixed replies. It makes the tests fast, free and the same every time."""

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app import schemas as sc
from app.graph import build_graph
from app.llm import ModelClient, Reply
from tests.samples import CV_TEXT, JOB, JOB_TEXT


class StandIn(ModelClient):
    """Answers like a well-behaved model. Tests replace one method to misbehave."""

    def __init__(self):
        super().__init__()
        self.calls: list[str] = []
        self.materials: list[str] = []
        self.gaps = {"N1": ("matched", ["F3"], False), "N2": ("matched", ["F3"], False),
                     "N3": ("transferable", ["F3"], True), "N4": ("missing", [], False),
                     "N5": ("missing", [], False)}

    async def ask(self, agent, prompt, material, shape, temperature=0.2, max_tokens=3000):
        self.calls.append(prompt)
        self.materials.append(material)
        data = getattr(self, prompt.split(".")[0])(material)
        return Reply(data, 1000, 200, 0.01, False)

    def job_analyst(self, _):
        return JOB.model_copy(deep=True)

    def interviewer_read_cv(self, _):
        return sc.ReadFacts(
            jobs=[sc.ReadJob(
                title="Operations manager", employer="Example Telecom", start="2020", end="2024",
                quote="Operations manager, Example Telecom, 2020 - 2024",
                duties=[sc.ReadDuty(text="Bills are printed on time every month",
                                    quote="Bills are printed on time every month"),
                        sc.ReadDuty(text="In charge of a team of 8 who moved billing to Azure in 2023",
                                    quote="In charge of a team of 8 who moved billing to Azure in 2023")])],
            education=[sc.ReadEducation(kind="education", name="BSc Physics", place="Example University",
                                        date="2015", quote="BSc Physics, Example University, 2015")],
            others=[sc.ReadOther(kind="skill", text="Azure", quote="Skills: Azure, Excel"),
                    sc.ReadOther(kind="skill", text="Excel", quote="Skills: Azure, Excel"),
                    sc.ReadOther(kind="personal", text="Married", quote="Married")])

    def interviewer_compare(self, _):
        return sc.GapReading(matches=[
            sc.ReadMatch(need=n, status=s, fact_ids=f, worth_asking=w) for n, (s, f, w) in self.gaps.items()])

    def interviewer_answer(self, material):
        said = material.split("<<<ANSWER\n")[1].split("\nANSWER>>>")[0]
        return sc.AnswerReading(
            answer_is="clear", question=f"New question {len(self.calls)}?",
            found=sc.ReadFacts(others=[sc.ReadOther(kind="other", text=said, quote=said)]))

    def writer(self, _):
        return sc.Draft(lines=[
            sc.Claim(section="summary", text="Operations manager with telecom experience.", fact_ids=["F1"]),
            sc.Claim(section="experience", under="F1", serves="N2", fact_ids=["F3"],
                     text="Led a team of 8 that moved billing to Azure in 2023."),
            sc.Claim(section="experience", under="F1", text="Bills are printed on time every month",
                     fact_ids=["F2"]),
            sc.Claim(section="skills", text="Azure", fact_ids=["F5"])])

    def letter_writer(self, _):
        return sc.LetterDraft(lines=[
            sc.LetterLine(paragraph=1, about="job", text="Moving systems to the cloud is central to this role.", serves="N2"),
            sc.LetterLine(paragraph=1, about="me", text="I led a team of 8 that moved billing to Azure in 2023.",
                          fact_ids=["F1", "F3"], serves="N2")])

    def fact_checker(self, material):
        lines = [int(x.split(":")[0]) for x in material.split("LINE ")[1:]]
        return sc.Verdicts(verdicts=[sc.ReadVerdict(line=n, supported=True, reason="Same meaning.") for n in lines])


class Run:
    """Drives one session through the graph, the way the app does."""

    def __init__(self, model, cv_text=""):
        self.model, self.saver = model, InMemorySaver()
        self.config = {"configurable": {"thread_id": "s1"}}
        self.given = {"job_text": JOB_TEXT, "contact": {"name": "Sana Sample"}}
        if cv_text:
            self.given |= {"cv_text": cv_text,
                           "old_file": {"pages": 3, "simple_layout": False, "has_contact": True}}

    async def start(self):
        return await self._go({"given": self.given})

    async def answer(self, text="", stop=False):
        return await self._go(Command(resume={"answer": text, "stop": stop}))

    async def generate(self, facts=None):
        state = await self.state()
        return await self._go(Command(resume={
            "facts": facts or state["facts"],
            "contact": {"name": "Sana Sample", "email": "sana@example.com"}}))

    async def _go(self, value):
        # A new graph every time proves that nothing lives only in memory of the program.
        await build_graph(self.model, self.saver).ainvoke(value, self.config)
        return await self.state()

    async def state(self):
        return (await build_graph(self.model, self.saver).aget_state(self.config)).values

    async def waiting_at(self):
        return (await build_graph(self.model, self.saver).aget_state(self.config)).next


@pytest.fixture
def model():
    return StandIn()


@pytest.fixture
def run_a(model):
    return Run(model)


@pytest.fixture
def run_b(model):
    return Run(model, CV_TEXT)
