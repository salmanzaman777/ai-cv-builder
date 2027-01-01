# Module 4: Fact-Checker and the full flow

Claude wrote the code and these notes for me. I reviewed them, and I commit and push every change myself.

## What it does

It checks every line before anyone sees it, and joins all the agents into one flow. It also adds a cover letter, only when the person asks for one.

## How it works

1. Code checks each line first. A number, name or tool that is not in the facts is refused. So is a skill in words that the facts do not use, and a line under the wrong job.
2. After that check, a line in the person's own words passes at once. The Fact-Checker then checks the meaning of all other lines. For example, "led" is refused when the person said "helped".
3. A refused line goes back to the Writer with the reason, three tries at most.
4. If it still fails, code removes it. The true fact behind it stays in the person's own words, if it passes the code check and its place is known: its own job, Projects or Skills.

## The agents

- **Job analyst:** lists what the employer wants
- **Interviewer:** collects facts with proof
- **Writer:** writes the lines
- **Fact-Checker:** accepts or refuses each line
- **Letter writer:** writes the cover letter

## Main files

- `app/graph.py`: the whole flow, built with LangGraph
- `app/agents/fact_checker.py` and `letter_writer.py`: the two new agents
- `app/guardrails.py`: the code check

## My choices

- **A fixed flow, not a manager agent:** the steps never change, so simple rules are cheaper and easier to test.
- **Code first, AI second:** code finds a wrong number for free. The AI is needed only for meaning.
- **The Fact-Checker never sees the job ad:** so it has no reason to be generous.

## Tests

100 tests pass, 42 of them new. One plants a lie and shows it being refused and removed.

On the real AI, the Fact-Checker caught 14 of 15 planted lies and refused none of the 15 true lines. The one it missed turned "with sales up 38%" into "raised sales by 38%". Version 2 of its instructions now covers cause and effect. With it, all 15 lies were caught and again no true line was refused. I used these same lines while improving the instructions, so the 10 unseen cases are the fairer test.

A later test showed one more slip. "31 students were given extra classes" became "Provided extra classes to 31 students", but the person never said who gave them. Version 3 covers this. Code also drops a line that only repeats another one. It does this after the check, and when it is not sure, it keeps both.

Claude then read all 8 finished CVs of the first practice evaluation line by line. Three faults had passed every check, and now code stops them:

- "Data analysis" stood under Skills, but the person never said it.
- On a second try, the Writer sent the whole CV again in other words, so some lines stood there twice.
- True sentences in the letter were refused because they named the employer. Now the employer of a fact counts as part of it, and the Fact-Checker sees where each fact happened.

In the second practice round, Claude found no false line, but two repeats: a line that only said its own heading again, and one piece of work told twice. Code now drops both.

In the third round the Fact-Checker refused a true line that stood word for word in the old CV, and the person's best result was lost. Now code accepts a line that is the same as its fact, because two equal texts need no judge. The Fact-Checker reads every line that says it in other words, and every sentence of the letter about the person.

Two lines about the same work can still both stay if one holds a word from the facts that the other does not.

## Questions I may be asked

**Why is the Fact-Checker a separate agent?**
Nobody checks their own work well, and an AI is no different.

**Where does the flow wait for a person?**
At each question, and before writing, so the person can confirm the facts.

**What if the checker gives no answer for a line?**
The line is refused. Only checked lines pass.
