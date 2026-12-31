# True CV

An AI CV builder that writes a CV for one job and never invents a fact. Portfolio Project 2, Agentic AI, Cohort 35.

It is being built in modules. Each module has its own notes.

| Module | What it adds | Notes |
|---|---|---|
| 1. Job analyst | Project set-up, the AI connection and the first agent | [NOTES.md](notes/module-1-job-analyst/NOTES.md) |
| 2. Interview | Reading a CV, privacy and the questions | [NOTES.md](notes/module-2-interview/NOTES.md) |
| 3. Writer and files | CV lines, the score, PDF and Word in three designs | [NOTES.md](notes/module-3-writer-and-files/NOTES.md) |
| 4. Fact-Checker | The check of every line, the full flow and the cover letter | [NOTES.md](notes/module-4-fact-checker/NOTES.md) |
| 5. Evaluation | 15 test cases, a judge and the comparison with one agent | [NOTES.md](notes/module-5-evaluation/NOTES.md) |
| 6. API and accounts | The web API, the database, sign-up and login | [NOTES.md](notes/module-6-api-and-accounts/NOTES.md) |
| 7. React pages | Every screen, for phone and computer | [NOTES.md](notes/module-7-react-pages/NOTES.md) |
| 8. Go live | The public address, monitoring and the hourly check | [NOTES.md](notes/module-8-go-live/NOTES.md) |

## Run the tests

They need no key, because a stand-in plays the model.

```
pip install -r requirements-dev.txt
python -m pytest -q
```
