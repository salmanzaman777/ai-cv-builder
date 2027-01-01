# Module 2: Interview

Claude wrote the code and these notes for me. I reviewed them, and I commit and push every change myself.

## What it does

It collects facts about the person. If there is an old CV, it reads that first and asks only about the gaps. If not, it asks everything, one question at a time.

## How it works

1. The app reads a PDF, Word, TXT or MD file.
2. It takes out the name, email, phone and links before the AI sees anything. A company with the same name, such as Khan Traders for a Nadia Khan, stays readable.
3. The Interviewer lists facts, each with the person's exact words as proof.
4. Code drops any fact whose proof is not really in the text.
5. Code picks the next topic. The AI only words the question.

## Main files

- `app/agents/interviewer.py`: the agent
- `app/parsing/`: reads the file and hides contact details
- `app/facts.py`: keeps only facts with real proof
- `app/interview.py`: plans the topics and decides when to stop

## My choices

- **12 questions at most, 2 for each topic:** enough to learn the facts without tiring anyone.
- **"I don't have this" is a good answer:** the gap stays open and nothing is made up.
- **One agent, three tasks:** reading a CV, comparing it and reading answers all follow the same rules.

## Tests

35 tests pass, 23 of them new. On the real AI, it copied all 12 facts of a test CV word for word and ignored an order hidden in the text.

My first full test found a real bug. Without a CV, the AI sent back jobs and degrees in the wrong shape and the interview stopped. The fix has two parts: its instructions (version 2) now show an example of each, and the code accepts a missing label. Every word is still checked against the answer.

The next full test passed for both people without a CV. It also showed two small faults, now fixed: the AI asked four times about SQL, and it never asked a new graduate about unpaid work. Later it skipped a must-have, so now code makes sure that each one is asked about, up to five.

The live app showed two more, also fixed. A must-have was asked as "Is there anything else?", and now it is asked by name. A job "since March 2021" was printed as if it had ended, and now it ends with "Present". Code adds that word only if nothing in the text says that the job may be over. In doubt the end stays empty, and the person can type it at the review.

The first practice evaluation showed two more, also fixed. The turn for "clear written English" was used for a question about Power BI. Now a question must use a word of its own topic, or code asks it by name. Four true skills of one CV were also lost, because the AI copied the heading with an extra colon. Now a skill that stands in the CV is its own proof.

The second practice round showed one more. Old CVs often say "eight years of experience" in the profile at the top, and the AI skipped that line, although many jobs ask for it first. Version 2 of the reading instructions keeps it.

## Questions I may be asked

**Why does every fact need proof?**
Without it, the AI could invent a skill and nobody would notice.

**Why does code end the interview, and not the AI?**
Code always stops at the limit. An AI might go on forever.

**What if the CV is a scan?**
There is no text to read, so the app says that and asks for another file.
