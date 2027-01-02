# Module 5: Evaluation

Claude wrote the code and these notes for me. I reviewed them, and I commit and push every change myself.

## What it does

It measures how honest and how good the CVs are, with numbers. It also shows if four agents really do better than one.

## How it works

1. There are 15 made-up people: 7 without a CV and 8 with one.
2. Gemini plays each person and answers only from a hidden fact sheet.
3. Code counts what it can: facts kept, score, questions, time and cost.
4. Gemini is the judge. It lists every invented line and gives marks from 1 to 5.
5. A second test mixes 15 lies with 15 true lines, to see what the Fact-Checker catches.

## Main files

- `evals/run_eval.py`: runs everything with one command
- `evals/cases/`: the 15 people
- `evals/judge.py`: the judge and its rules
- `evals/check_lies.py`: the lie test

## My choices

- **The judge is a different AI from the Writer:** an AI tends to like its own style.
- **The single agent gets the same instructions and limits:** that keeps the comparison fair.
- **Only 5 of the 15 cases are for practice:** the other 10 show how the app does on people it has not seen.
- **The agents run on Cloudflare here too:** my first try used Google's free Gemma, and all 5 cases stopped on Google's server errors. Cloudflare is also what the live app uses.
- **A stopped run can carry on:** finished cases are kept between runs, so I stay inside the free daily allowance. A case that failed because of the design itself stays failed. Trying until it works would hide the failure. A case that stopped because the AI was busy or the free units ran out is tried again, also when only its letter was missing.
- **Only two of the judge's rules see the job ad:** otherwise a nurse who applies for an accounting job loses marks even for grammar.

## Tests

116 tests pass, 16 of them new. The real results go into EVAL.md after the first full run.

The first practice run (v4) did its job: it showed real faults while the 10 unseen cases were still untouched. Four agents finished 5 of 5 cases, and the single agent 3 of 5. The judge missed the worst fault, a project under the wrong job. Claude found it by reading every line, and fixed the faults with a test for each.

In the second round (v5, four agents only) the judge called 4 of 54 lines invented. Claude read them all: two are true ("Influencer marketing" for someone who works with 12 influencers), and two are loose wording ("performance changes"). Each need and its search words are now saved too, so a score can be explained later.

In the third round (v6) no line was called invented, 0 of 43. One case is missing, because an AI service refused a call at that moment. The free units had not run out, because other cases finished after it. Reading it showed two faults of another kind: a true line was refused, and the score called a word missing that was there. Both are fixed.

In the fourth round (v7) all 5 cases finished. The judge called 2 of 54 lines invented, and both are true: they come from the person's duties, not from the skills list. Claude read every line and found no false one, so the agents stay as they are. One weakness stays: the Writer sometimes leaves out true duties.

## Questions I may be asked

**Why use made-up people?**
I know the full truth about them, so I can prove when a line is invented. It also keeps real CVs private.

**Can I trust the judge?**
Not blindly. I score some CVs by hand and compare my marks with the judge's.

**When do I call one design better?**
Only when nearly all cases point the same way, so it is not just luck.
