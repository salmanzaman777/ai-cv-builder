# True CV: rules for Claude Code

An AI CV builder for a course project. It writes a CV for one job and never invents a fact.

## Commands
- Tests: `python -m pytest -q`
- Model check, on GitHub only, because the keys live there: Actions > Model check > Run workflow

## Never
- Commit, push, merge or tag. Salman reviews every change and commits it in GitHub Desktop.
- Read, print or ask for a key. Keys live in GitHub's and Vercel's own secret boxes. `.env.example` holds names only.
- Use a real person's CV in a test, a sample or a prompt. The made-up person is Sana Sample.
- Install a package that is not in `requirements.in` without asking.

## Code
- Python 3.13. A docstring on each module, class and public function, saying why in plain words.
- One job per file. Agents live in `app/agents/`, their prompts in `app/prompts/` with a version in the name.
- A prompt change is a new version file, so old results can be made again.
- Code decides the path, the limits and the score. Models only read and write text.
- Every model call goes through `ModelClient.ask`. Nothing else may call a provider.
- Logs hold names, times and counts, never text from a CV or a job description.

## Each module
- Work module by module. Each one has `notes/module-N-name/NOTES.md`.
- After a change, run all tests and update that module's NOTES.md. Keep it short, plain and true.
- Then list what Salman should check himself.
