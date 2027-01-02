# True CV

**An AI CV builder that writes a CV for one job and never invents a fact.**
Portfolio Project 2, Agentic AI, Cohort 35. Instructor: Osama Izhar.

- **Try it:** https://ai-cv-builder-xi.vercel.app. No sign-up is needed.
- **API page:** the same address with `/docs`
- **Why it is built this way:** [DESIGN.md](DESIGN.md)
- **Proof for each guardrail and edge case:** [docs/evidence](docs/evidence/README.md)
- **How AI helped me build it:** [AI_USAGE.md](AI_USAGE.md)

## What it does

| Path | You give | It does |
|---|---|---|
| **A. New CV** | A job ad | Asks up to 12 questions, then writes the CV |
| **B. Better CV** | A job ad and your old CV | Shows the gaps, asks only about those you may be able to fill, then rewrites the CV and lists each change |

Both paths end with a PDF and a Word file, a score, and the full list of what each agent did. A cover letter is there if you ask for it.

## The agents

Blue boxes are agents. Grey boxes are plain code. Yellow boxes wait for a person.

```mermaid
flowchart TD
    S([Job ad, with or without a CV]) --> R{Is there a CV?}
    R -->|Path A: no| J[Job analyst]
    R -->|Path B: yes| J
    R -->|Path B: at the same time| I1[Interviewer: read the CV]
    J --> G{Is it a job ad?}
    G -->|No| X([Stop with a clear message])
    G -->|Yes| M[Compare the job with the facts]
    I1 --> M
    M --> Q[/Person answers a question/]
    Q --> I2[Interviewer: save facts, word the next question]
    I2 -->|A topic is open and fewer than 12 asked| Q
    I2 -->|Complete, 12 asked, or That is enough| C[Interviewer: compare again]
    M -->|Nothing to ask| C
    C --> P[/Person confirms the facts/]
    P --> W[Writer]
    W --> K[Code check: numbers, names, tools]
    K --> F[Fact-Checker]
    F -->|Some lines failed, fewer than 3 tries| W
    F -->|3 tries used| D[Remove the failed lines]
    F -->|All passed| A[Score, change log, two-page limit]
    D --> A
    A --> E([PDF and Word])
    A -->|Only if asked| L[Letter writer]
    L --> K2[Code check]
    K2 --> F2[Fact-Checker]
    F2 -->|Failed, fewer than 3 tries| L
    F2 -->|Done, failed sentences removed| E2([Cover letter])

    classDef agent fill:#dbe7ff,stroke:#2f5bd0,color:#111
    classDef code fill:#eceff3,stroke:#7a8594,color:#111
    classDef person fill:#fff1c9,stroke:#c79a1b,color:#111
    class J,I1,I2,C,W,F,L,F2 agent
    class M,K,D,A,K2 code
    class Q,P person
```

On path B, the box "Compare the job with the facts" is done by the Interviewer. On path A there are no facts yet, so code makes the first plan.

| Agent | Its one job |
|---|---|
| Job analyst | Lists what the employer wants |
| Interviewer | Collects facts, each with the person's own words as proof |
| Writer | Writes the CV lines and names the facts behind each one |
| Fact-Checker | Says if each line is supported. It never sees the job ad |
| Letter writer | Writes the cover letter, held to the same rules |

## What it is built with

| Part | Tool |
|---|---|
| Agents | LangGraph, with Gemma 4 26B on Cloudflare Workers AI |
| API | FastAPI |
| Pages | React and TypeScript |
| Files | ReportLab for PDF, python-docx for Word |
| Database | Neon Postgres |
| Monitoring | Langfuse |
| Host | Vercel |

## Where things are

```
app/            the API, the graph, the rules
  agents/       one file for each agent
  prompts/      one versioned file for each task
  parsing/      reads files, hides contact details
  scoring/      the score and the change log
  rendering/    PDF, Word and the three designs
frontend/       the React pages
evals/          15 cases, the judge and the single agent
notebooks/      each agent on its own, then the full graph
notes/          my notes for each module
tests/          pytest, for the code and the API
docs/evidence/  proof and screenshots
```

## Run it yourself

You need Python 3.13, Node 24 and a Postgres database. Copy the names from `.env.example` into your environment and add your own values.

```
pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
uvicorn app.main:app --port 8000
```

Then open `http://127.0.0.1:8000`.

## Run the tests

They need no key, because a stand-in plays the model.

```
pip install -r requirements-dev.txt
python -m pytest -q
npm --prefix frontend test
```

The API tests also need `TEST_DATABASE_URL`, the address of an empty Postgres database. Without it, they are skipped.

## Run the evaluation

It needs a Cloudflare or a Google key for the agents, and a Google key for the judge.

```
python -m evals.run_eval --design both
```

## My notes for each module

[1. Job analyst](notes/module-1-job-analyst/NOTES.md) ·
[2. Interview](notes/module-2-interview/NOTES.md) ·
[3. Writer and files](notes/module-3-writer-and-files/NOTES.md) ·
[4. Fact-Checker](notes/module-4-fact-checker/NOTES.md) ·
[5. Evaluation](notes/module-5-evaluation/NOTES.md) ·
[6. API and accounts](notes/module-6-api-and-accounts/NOTES.md) ·
[7. React pages](notes/module-7-react-pages/NOTES.md) ·
[8. Go live](notes/module-8-go-live/NOTES.md)
