# Module 7: React pages

Claude wrote the code and these notes for me. I reviewed them, and I commit and push every change myself.

## What it does

It gives the app its screens for phone and computer: start, questions, review, results, my CVs and login.

## How it works

1. The pages are built with React.
2. The server says which stage a CV is in, and the page shows that screen. So a reload never loses the place.
3. While the agents work, the page asks for news every 3 seconds and shows each step.

## Main files

- `frontend/src/screens/`: one file for each screen
- `frontend/src/api.ts`: the only file that talks to the server
- `frontend/src/parts/SideBySide.tsx`: old and new lines with changed words marked
- `frontend/src/app.css`: the look, made for phones first

## My choices

- **React and no extra libraries:** the app is small, so more tools would only make it harder to explain.
- **The person confirms the facts before any writing:** they stay in control.
- **The login pass sits in a cookie that scripts cannot read:** that makes it much harder to steal.

## Tests

14 page tests pass, on top of the 175 from before. I still have to check the look on a real phone and computer.

## Questions I may be asked

**How does the page know what to show?**
It asks the server for the stage, such as "interview" or "done".

**What if the internet drops?**
The page says so. The work is saved on the server and can go on.

**What if a CV holds harmful code?**
It is shown as plain text and never runs.
