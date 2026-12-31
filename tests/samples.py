"""The made-up person, job and facts that several tests share."""

from app import schemas as sc

JOB_TEXT = (
    "Cloud Operations Manager, Northwind Telecom. Required: experience leading a team, a cloud "
    "migration, hands-on AWS and a security clearance. Nice to have: Power BI. You will plan "
    "migrations, manage suppliers and report uptime and cost to the CTO each month."
)
CV_TEXT = """[name]
Operations manager, Example Telecom, 2020 - 2024
Bills are printed on time every month
In charge of a team of 8 who moved billing to Azure in 2023
Education
BSc Physics, Example University, 2015
Skills: Azure, Excel
Married"""


def need(name, must, *words):
    return sc.Need(name=name, must_have=must, search_words=list(words))


JOB = sc.JobProfile(
    is_job_ad=True, role="Cloud Operations Manager", company="Northwind Telecom", keywords=["AWS", "Azure", "Power BI"],
    needs=[need("Lead a team", True, "team of", "led a team"),
           need("Cloud migration", True, "to Azure", "cloud migration"),
           need("AWS", True, "AWS"), need("Security clearance", True, "clearance"),
           need("Power BI", False, "Power BI")],
)

QUOTE = "I led a team of 8 and we moved the billing system to Azure in 2023."
FACTS = {f.id: f for f in [
    sc.Fact(id="F1", kind="job", text="Operations manager, Example Telecom (2020 to 2024)", source="cv",
            where="CV", quote="x", confirmed=True,
            fixed={"title": "Operations manager", "employer": "Example Telecom", "start": "2020", "end": "2024"}),
    sc.Fact(id="F2", kind="job", text="Clerk, Łódź Print", source="cv", where="CV", quote="x", confirmed=True,
            fixed={"title": "Clerk", "employer": "Łódź Print"}),
    sc.Fact(id="F7", kind="duty", under="F1", text=QUOTE, source="answer", where="Question 3", quote=QUOTE, confirmed=True),
    sc.Fact(id="F8", kind="education", text="BSc", source="cv", where="CV", quote="x", confirmed=True,
            fixed={"name": "BSc Physics", "place": "Şişli University", "date": "2015"}),
    sc.Fact(id="F9", kind="skill", text="Azure", source="cv", where="CV", quote="x", confirmed=True)]}


def line(text, under="F1", ids=("F7",)):
    """One CV line under a job."""
    return sc.Claim(section="experience", text=text, fact_ids=list(ids), under=under)
