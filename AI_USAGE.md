# How I used AI

Claude wrote the code, the tests and the first draft of every document, this page too. I set the rules, made the decisions and approved every change. Here is who did what, with proof.

## One idea, used twice: a person in the loop

**In the app,** AI asks and writes, and the person decides. The app stops at every question. It stops again before the CV is written, so that the person can confirm, edit or delete each fact.

**While building it,** I worked the same way:

1. Claude makes one change, with a test, and tells me what can still go wrong.
2. I accept it, change it or stop it.
3. I commit it, and GitHub runs all the tests again.
4. I merge it.

Claude was not allowed to skip me: [`.claude/settings.json`](.claude/settings.json) blocks its commits and pushes. Up to pull request 19, I made all 31 commits and every merge myself.

## Decisions I made

| What happened | What I decided | Proof |
|---|---|---|
| The plan was written | Claude had to search it for gaps before I handed it in. It found 23, and each got a fix | The plan, page 20 |
| The code that removes repeats also removed true lines | If it is not sure that two lines say the same thing, both stay | `test_true_lines_that_only_look_alike_all_stay` |
| A change was ready, and its tests were green | I first asked: can it lose a true line, print a false one, or show the person's name to the AI? It could do all three, so they were fixed before the merge | `test_a_kept_fact_is_never_printed_in_a_wrong_place`, `test_the_persons_own_name_is_still_hidden` |
| Those three goals can pull against each other | My order: no false line, then hide the name, then keep true facts | `remove_lines` in `app/graph.py` |
| Some projects belong to no job | They go under Projects, never under an employer | `test_a_project_without_a_job_is_kept_under_projects` |
| The live app stopped at its first step | I tried it again and gave Claude the log and the AI host's usage page | `test_used_up_units_say_when_to_come_back` |

## Where AI was wrong

- **It guessed.** Claude said that the AI host was only busy. My next tries and the log showed the real reason: the host said that the free units were used up.
- **The AI judge missed the worst fault.** In a practice CV, a project stood under the wrong job. Claude found it only by reading every line. Now code stops it.
- **Its own code could leak.** A failed call could have sent CV text to the monitoring tool. This was fixed before I switched the tool on.

That is why no AI has the last word. Code decides the path, the limits and the score. AI reads and writes text. A person approves.

## Who did what

| Me | Claude |
|---|---|
| Chose the project, approved the plan and handed it in | Researched and drafted the plan |
| Set the rules and made the decisions | Wrote the code, the app's prompts, the tests and the documents |
| Opened the accounts and saved every key | Never got a key |
| Started every evaluation run and tested the live app | Built the evaluation and read its results line by line |
| Committed and merged every change | Explained each step to me |

## Tools, models and settings

| AI | Used for |
|---|---|
| Claude Opus 5.6 in a planning chat | The plan and the first version of each module |
| Claude Opus 5.6 in Claude Code | Fixes, tests, checks and documents in this repository |
| Gemma 4 26B on Cloudflare | All agents of the app |
| gpt-oss-20b on Cloudflare | Tested as a second Fact-Checker |
| Gemini 3.5 Flash-Lite | The judge and the simulated candidate in the evaluation |

- **My rules for Claude:** [`CLAUDE.md`](CLAUDE.md)
- **Models and limits of the app:** [`app/config.py`](app/config.py)
- **Temperature, how freely a model writes:** 0 to 0.2 for reading and checking, 0.4 for the CV, 0.5 for the letter

## Prompts, chat history and my own understanding

- **Prompts inside the app:** [`app/prompts/`](app/prompts) and [`evals/prompts/`](evals/prompts). A changed prompt gets a new version number, so old results can be made again.
- **What I asked Claude, and the full chat history:** `docs/ai/`. I add them last, so that nothing is missing.
- **"AI did it" is not an answer.** So each module has [notes](notes) in plain words, with the questions I may be asked.
