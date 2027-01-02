# Module 1: Job analyst

Claude wrote the code and these notes for me. I reviewed them, and I commit and push every change myself.

## What it does

It reads a job ad and makes a clean list: the role, the company, the duties, and what the employer needs. Each need is a must-have or a nice-to-have. Every later agent uses this list.

## How it works

1. The job text is wrapped in markers, so the AI treats it as text to read and not as orders.
2. Gemma 4 sends back the list in a fixed format.
3. Code checks the format. If it is wrong, the AI gets one more try. Then the app stops with a clear error.
4. Code removes repeats and puts must-haves first.

## Main files

- `app/agents/job_analyst.py`: the agent
- `app/prompts/job_analyst.v2.md`: its instructions. Version 1 stays in the folder as history
- `app/llm.py`: the only file that talks to the AI
- `app/config.py`: all limits and settings

## My choices

- **Gemma 4 on Cloudflare:** it is free and needs no bank card.
- **One repair only:** more tries cost time and free units.
- **Patience when the AI is busy:** the app waits 2, 4, 8 and 16 seconds and asks again each time.
- **Age, gender, religion and looks are ignored:** they have no place in a CV.

## Tests

12 tests pass with a stand-in for the AI.

Then I ran it on the real AI, on 31 December. It read 10 of 10 job ads and refused the recipe. A typical ad took 5 seconds, and the slowest took 25. All 11 calls used 153 of the 10,000 free units for the day.

On 2 January the live app stopped at its first step. The log showed that Cloudflare refused the calls. Cloudflare sends the same error for two reasons: it is busy, or the free units of the day are used up. The app could not tell them apart. Now it reads the words of the error: if the AI is busy, it waits and asks again, and if the units are used up, it says so at once.

The new log then showed the real reason that day: Cloudflare said that the units were used up. Its own page showed only 1,680 of 10,000 at that time, and I do not know why. Claude first took it for a busy AI, and that was wrong.

## Questions I may be asked

**What happens when the AI is busy?**
The app tries again for about 35 seconds. Only then does it ask the person to try later.

**Why check the reply if the AI already knows the format?**
An AI can still get it wrong. A small check here stops a wrong list from spoiling the whole CV.

**What if someone pastes a recipe?**
The agent says it is not a job ad, and the app asks for the right text.

**What would I improve next?**
Reading the job straight from a web link.
