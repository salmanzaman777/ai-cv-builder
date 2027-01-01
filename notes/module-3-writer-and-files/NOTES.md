# Module 3: Writer and files

Claude wrote the code and these notes for me. I reviewed them, and I commit and push every change myself.

## What it does

It writes the CV, gives it a score, and makes PDF and Word files in three designs. For an old CV, it also shows the old and new lines side by side.

## How it works

1. The Writer uses only facts the person has confirmed, and names the facts behind each line.
2. Code adds job titles, employers and dates straight from those facts. The Writer cannot change them.
3. A fixed formula gives the score out of 100.
4. The same lines become a PDF, a Word file and the page preview.

## Main files

- `app/agents/writer.py`: the agent
- `app/scoring/ats.py`: the score
- `app/scoring/side_by_side.py`: marks the changed words
- `app/rendering/`: the files and the three designs

## My choices

- **The score is a formula, not an AI's opinion:** the same CV always gets the same score.
- **One column and no tables:** hiring software reads that best.
- **A design changes the look, never the words:** a test proves it.

## Tests

58 tests pass, 23 of them new. One test reads the PDF the way hiring software does. It found the name and email stuck together, and that is now fixed.

A full test on the real AI found another fault. A new graduate had no job, so the lines about a study project had no job to stand under, and code removed them. Now code puts such lines under Projects. The Writer's instructions are at version 4.

The first practice evaluation showed the opposite: a university project was printed under the shop where the person had helped out. Now a line stands under a job only if its facts belong to that job.

The third round showed a fault in the score. It said that "recruitment" was missing, although it stood in the CV twice, because it looked only for the search words that the AI had chosen. Now a need also counts when one line of the CV holds all of its own words.

## Questions I may be asked

**How do I know where a line came from?**
Every line carries the numbers of its facts, and the app shows them.

**Is this the employer's real score?**
No. It is my own estimate, and the app says so.

**What if the CV is too long?**
Code removes the last lines of the oldest jobs until it fits on two pages.
