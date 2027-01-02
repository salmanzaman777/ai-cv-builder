# Design

Every decision, why I made it, what I rejected and what it costs me. Numbers marked **[measure]** come from the evaluation and are filled in after it runs.

1. [The agents](#1-the-agents)
2. [How they work together](#2-how-they-work-together)
3. [The other decisions](#3-the-other-decisions)
4. [The API](#4-the-api)
5. [Guardrails and privacy](#5-guardrails-and-privacy)
6. [Testing](#6-testing)
7. [What changed from my plan](#7-what-changed-from-my-plan)

## 1. The agents

**Four agents make a CV. A fifth writes a cover letter, only when the person asks for one.** Everything that can be plain code is plain code.

### Why four

The one rule I started from: nobody checks their own work well. So the Writer and the Fact-Checker must be apart. The other two follow from what they need to see.

| Design | Why I rejected it |
|---|---|
| One agent | It would check lines it knows it wrote. I built it anyway, with the same model, prompts, code checks and limits, to compare. Result: **[measure]** |
| Three agents | The job and the old CV could not be read at the same time |
| Seven agents and a supervisor | More model calls, for work that code does better: scoring, comparing old and new, making files |

### Each agent

| | Job analyst | Interviewer | Writer | Fact-Checker | Letter writer |
|---|---|---|---|---|---|
| **Role** | Lists what the employer wants | Collects facts, from the CV and by asking | Writes the CV lines | Says if each line is supported | Writes the cover letter |
| **Why an agent, not code** | Every ad is worded differently | It must understand free text and word a fitting question | Good wording needs judgment | "Led" and "helped" differ in meaning. Code cannot see that | The same as the Writer |
| **Gets** | The job text | The job profile, the CV text or the last answer, the facts so far | The job profile and confirmed facts. On a retry, the failed lines and reasons | Each line beside the facts it names, nothing else | The same as the Writer |
| **Gives** | `JobProfile` | `ReadFacts`, `GapReading`, `AnswerReading` | `Draft`, a list of `Claim` | `Verdicts` | `LetterDraft` |
| **Stops when** | It has replied once | No topic is open, 12 questions are asked, or the person presses "That is enough" | Every line passes, or after three tries | Every line has a verdict | Every sentence passes, or after three tries |
| **Then** | The gap table | The person's review | The code check | The score, or back to the Writer | The code check |
| **Model** | Gemma 4 26B | Gemma 4 26B | Gemma 4 26B | Gemma 4 26B, tested against gpt-oss-20b | Gemma 4 26B |

**Tools: none, on purpose.** No agent can open a file, a web page or the database. Each one gets text and returns JSON. So a hidden command in a CV has nothing to switch on.

**The Fact-Checker never sees the job ad.** It has no reason to be generous to a line just because the employer would like it.

### Work that is plain code

| Step | Why code is enough |
|---|---|
| Read the file and hide contact details | The same file always gives the same text |
| Keep a fact only if its quote is in the source | A text comparison |
| Pick the next topic and stop the interview | An `if` never forgets the limit |
| Compare numbers, names and tools with the facts | Free, exact and instant |
| Score, change log, PDF and Word | A person can check the sum by hand |

## 2. How they work together

**A fixed sequence with one router, one parallel step and two loops**, built with LangGraph. The picture is in the [README](README.md).

- **Router:** a CV in the request means path B, no CV means path A. It is one function, `pick_path`, and one app.
- **Parallel:** on path B, the job and the CV are read at the same time.
- **Interview loop:** stops at 12 questions, 2 for each topic.
- **Write-and-check loop:** stops after 3 tries. Then code removes what still fails.
- **Money limit:** both loops also stop when a CV has used its share of the free units.
- **Busy AI:** each call waits 2, 4, 8 and 16 seconds and asks again. When the free units of the day are used up, it stops at once and says when to come back.

**Why a fixed order and not a supervisor agent?** I already know the right order. A supervisor would cost a model call to choose a step that an `if` can choose, and it could skip the Fact-Checker.

**Why LangGraph?** It pauses for a person, saves every step and continues later. I rejected Google ADK (a pause needs three IDs, not one), CrewAI (a far larger install), n8n and Dify (a second server to run), and plain Python (I would have to write saving and resuming myself). The cost: more ideas to learn.

**Shared state.** All steps read from one `State`. Each step returns only the part it changes. Agents never read each other's free text: every reply is JSON, checked by a Pydantic class. A wrong shape gets one repair, then the call stops with a clear error.

## 3. The other decisions

### Model for each agent
**Chosen:** Gemma 4 26B on Cloudflare Workers AI for all agents. It is free for 10,000 units a day, and Cloudflare says it does not train on the text. The model name is a setting for each agent, so I can change just one.
**Rejected:** Gemini free (Google may use the text, which is not acceptable for a real CV), Gemini paid (costs money), Groq free (too few tokens a day).
**I give up:** perhaps some quality. Larger paid models may write better.
**Numbers:** **[measure]** units, tokens, seconds and quality for each CV. The two Fact-Checker models: **[measure]** of 15 lies caught.

### Reading files
**Chosen:** pypdf and python-docx. A two-column page is read one column at a time. Tables keep their rows together. A file with fewer than 200 readable characters is refused.
**Rejected:** PyMuPDF (its free license would bind my code too), reading scans with OCR (one misread digit becomes a false fact), and AI layout tools (they need a bigger server).
**I give up:** scans. The person is told why, and can start from scratch.

### Interview
**Chosen:** one question at a time. Code plans the topics: jobs, education, up to five must-haves, unpaid work, a project, a result, anything else. The Interviewer words the questions. On path B it asks only about must-haves that this person could plausibly have.
**Rejected:** a form (it asks what this job does not need), an open chat (no natural end), and asking about every gap (it feels like a test the person is failing).
**I give up:** completeness. Twelve questions cannot cover 20 years, so the person can add facts at the review.

### Truthfulness
A line must pass seven steps.

1. **Quote it:** a fact is kept only if its exact words are in the CV or the answer.
2. **Confirm it:** the person confirms, edits or deletes each fact.
3. **Cite it:** each line names its facts.
4. **Compare it:** code refuses a number, name or tool that is not in those facts.
5. **Judge it:** the Fact-Checker decides on the meaning. Only a line that is word for word its own fact skips this step, because two equal texts need no judge.
6. **Fix or remove it:** three tries, then the line is removed.
7. **Read it:** the person sees the CV before the download.

Employers, titles, dates and degrees are never written by a model. Code prints them from the facts. Only the style of a date may change, such as "March 2019" to "Mar 2019".
**Rejected:** a strict prompt alone (a request, not a control), and blocking the whole CV for one bad line.
**I give up:** some true lines. A strict checker sometimes refuses a line that is worded too freely.

### Score
**Chosen:** a formula. Must-haves 60, nice-to-haves 20, sections 10, length 5, format 5. A need counts when the CV holds one of its search words, or one line holds all of its own words. The search words are fixed once, so before and after are compared fairly. Repeating a word earns nothing.
**Rejected:** asking a model for a score, because it can change on each run.
**I give up:** nuance. It sees that a skill is there, not how strong it is. The app says that this is my estimate and not an employer's score.

### Template and files
**Chosen:** ReportLab for PDF and python-docx for Word, both from the same `CvDocument`. One column, standard headings, real text, no tables. Three designs change the look and never the words.
**Rejected:** WeasyPrint and headless Chrome (they need system software that a plain Python host lacks), and an online converter (one more company would see the CV).
**I give up:** Urdu and Arabic script for now. The app says so instead of printing it wrong.

### State and sessions
**Chosen:** Neon Postgres with LangGraph's own saver. Private text is encrypted by the app before it is saved. A session belongs to one token. It is deleted by the person, or after 7 days.
**Rejected:** SQLite (lost when the host clears its disk) and Redis (one more service, nothing gained).
**Two clicks at once:** each answer carries its question number, and one database statement takes the lock. So one answer is saved once.

### Prompts
**Chosen:** one file for each task, with a version number. The same order each time: role, rules, two to four examples, reply format. Text from people sits between markers, and the prompt says it is material to read and not orders. Each prompt holds a private marker, so code can see if a prompt leaks.
**Rejected:** prompts inside the code, and one long prompt for everything.

### Host and pages
**Chosen:** Vercel Hobby. One FastAPI program serves the API and the React pages, so there is one address and no cross-site set-up.
**Rejected:** Google Cloud Run (needs a bank card) and Render Free (sleeps after 15 minutes). Render stays my backup.

### Accounts
**Chosen:** everyone gets a signed token (JWT). A guest gets one at once, so nobody must sign up to try the app. A member gets one after login. Passwords are stored as salted scrypt hashes. The email is stored only as a keyed fingerprint.
**I give up:** resetting a forgotten password, because the app never sends mail.

### Monitoring
**Chosen:** Langfuse. It records time, tokens and errors for each agent and path. Text is replaced by the word "hidden" twice: before the call, and again by a masking function. Of an error, only its name is sent, because an AI host can repeat the CV inside its error.
**Rejected:** plain logs, because they cannot show which agent is slow.

## 4. The API

Live examples for every route are at `/docs`.

| Step | Route | Good reply |
|---|---|---|
| Get a guest token | `POST /auth/guest` | 200 |
| Open an account, log in, log out | `POST /auth/signup`, `/auth/login`, `/auth/logout` | 201, 200, 204 |
| See or delete the account | `GET` or `DELETE /auth/me` | 200, 204 |
| Start with a job, and a CV or not | `POST /sessions` | 201 |
| List my CVs | `GET /sessions` | 200 |
| Read the stage, question, gaps and facts | `GET /sessions/{session}` | 200 |
| Answer a question | `POST /sessions/{session}/answers` | 200 |
| Send confirmed facts and make the CV | `POST /sessions/{session}/cv` | 201 |
| Carry on after a failure | `POST /sessions/{session}/continue` | 200 |
| See each agent's steps and verdicts | `GET /sessions/{session}/activity` | 200 |
| See the score and the changes | `GET /sessions/{session}/report` | 200 |
| Make a cover letter | `POST /sessions/{session}/letter` | 201 |
| Download files | `GET /sessions/{session}/cv.pdf`, `cv.docx`, `letter.pdf`, `letter.docx` | 200 |
| Delete everything | `DELETE /sessions/{session}` | 204 |
| List the three designs, check that the app is well | `GET /templates`, `/health` | 200 |

Every error has the same two parts: a short name for programs and a plain sentence for people.

| Code | Example |
|---|---|
| 400 | A recipe in place of a job ad, or a scan with no text |
| 401 | No token, or a false one |
| 404 | A session that does not exist, or that belongs to someone else |
| 409 | Making the CV before the interview is complete |
| 413 | A file over 4 MB. The host accepts 4.5 MB, and a text CV is far smaller |
| 415 | A picture in place of a CV |
| 422 | An empty answer |
| 429 | The daily limit, no free units left, or too many requests in a minute |
| 503 | The model or the database is down. The work is saved |

## 5. Guardrails and privacy

The list of each guardrail and the test that proves it is in [docs/evidence](docs/evidence/README.md).

- **Never logged:** CV text, answers and contact details. A log line holds a random number, the route, the code and the time.
- **Never sent to a model:** the name, email, phone and links found in the CV. A nickname can slip through.
- **Left out of the CV:** age, religion, marital status and photo, unless the person ticks them.

## 6. Testing

| Layer | What it proves | Why this way |
|---|---|---|
| Notebooks | Each agent works with the real model, then the full graph | I can see and judge each reply |
| Code and graph tests | Every rule and both limits hold | A stand-in model is free, fast and gives the same result each time |
| API tests | Both paths, from the first request to both files, on a real Postgres | It finds errors between the parts |
| Page tests | Each screen shows the right thing | They run without a server |
| Evaluation | How good and how honest the CVs are | Only the real model can show this |

**What a stand-in cannot show:** how the real model behaves. That is why the evaluation is separate, and why its results get their own page, EVAL.md.

## 7. What changed from my plan

| My plan (28 December) | Now | Why |
|---|---|---|
| HTML pages with HTMX | React | A bonus item. The API stayed the same |
| No accounts, a private cookie | Guest tokens and accounts | A bonus item. Guests still start at once |
| One template | Three designs | A bonus item |
| Cover letter after the core | A fifth agent, in the evaluation too | A bonus item, held to the same rules |
| PDF and Word only | TXT, MD and LinkedIn PDFs too, and a job ad as a file | A bonus item |
| Built in GitHub Codespaces | Built in modules on my PC, tested on GitHub's servers | Each module has its own notes, tests and branch |
| The Interviewer writes the first question | On path A, code asks it | It is always about the latest job, so a model call adds nothing |
| The gap table is made once | It is made again after the interview | The answers can close gaps |
| Work goes on in one request | An extra route, `/continue` | After a failure, the app carries on from the last saved step |
