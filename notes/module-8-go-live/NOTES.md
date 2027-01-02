# Module 8: Go live

Claude wrote the code and these notes for me. I reviewed them, and I commit and push every change myself.

## What it does

It puts the app on a public address and shows how well it runs.

## How it works

1. I push to GitHub, and Vercel puts the new version online.
2. Neon keeps the database, and Cloudflare runs the AI.
3. I start one GitHub workflow by hand, once. It makes the database tables.
4. Langfuse shows the time, cost and errors of each agent. It never gets CV text. Of an error, it gets only the name.
5. GitHub checks the app every hour. The same check deletes CVs older than 7 days.

## Where the keys are

- **For the live app:** Vercel, Settings, Environment Variables
- **For tests with the real AI:** GitHub, Settings, Secrets and variables, Actions

No key is in the code, a file or a chat.

## My choices

- **Free services only:** none of them has my bank card, so there can be no surprise bill.
- **A daily limit for each visitor:** one person cannot use up the free units for everyone.
- **Three CVs a day are kept for the marker:** a review code opens them.

## Checks on the live app

| Check | Result |
|---|---|
| New CV from start to PDF, on a phone | to fill in |
| Old CV from start to PDF, on a computer | to fill in |
| Cover letter and all three designs | to fill in |
| Langfuse shows each agent and no CV text | 2 January: one refused call arrived with its agent, time, path and the error's name, and no text. A whole CV: to fill in |

## Questions I may be asked

**What do I check first if the app is slow?**
Langfuse, because it shows which agent took the time.

**Why does Langfuse get only the name of an error?**
An AI host can repeat my request inside its error, and the request holds the CV. On 2 January Claude tried 11 kinds of failure on a local test server. In one of them, CV text was in the trace. Now only names leave, such as RateLimitError, and a test checks it.

**Why does Langfuse show a cost when I pay nothing?**
I stay inside Cloudflare's free units. I gave Langfuse Cloudflare's normal price, $0.10 for a million tokens in and $0.30 for a million out, so that I can see what a CV would cost.

**What happens when the free limit is used up?**
The app says so in plain words and keeps the work. It opens again at 5 AM Karachi time. If the AI is only busy, the app waits and tries again by itself.

**What if an update breaks the app?**
Vercel keeps the older versions, so I can go back to the last good one.
