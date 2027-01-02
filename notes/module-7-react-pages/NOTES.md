# Module 7: React pages

Claude wrote the code and these notes for me. I reviewed them, and I commit and push every change myself.

## What it does

It gives the app its screens for phone and computer: start, questions, review, results, my CVs and login.

## How it works

1. The pages are built with React.
2. The server says which stage a CV is in, and the page shows that screen. So a reload never loses the place.
3. While the agents work, the page asks for news every 3 seconds. It shows each step and the verdict of each line.

## Main files

- `frontend/src/screens/`: one file for each screen
- `frontend/src/api.ts`: the only file that talks to the server
- `frontend/src/parts/Proof.tsx`: finds the person's own words behind each line of the CV, and shows them
- `frontend/src/parts/SideBySide.tsx`: old and new lines with changed words marked
- `frontend/src/parts/Stage.tsx`: the black top with the five steps
- `frontend/src/app.css`: the look, made for phones first. All colours stand in its first lines
- `NEW-LOOK.md`, in this folder: the design that I approved before it was built

## My choices

- **React and no extra libraries:** the app is small, so more tools would only make it harder to explain.
- **One colour, one job:** blue means "act here" or "you are here". Green means "done" or "proved".
- **The ring of light has a reason:** it shows what can be used, what comes next, or that the app is working. It turns three times and then rests.
- **Lighter blue, but still easy to read:** a test checks the contrast of every pair of colours.
- **The photo on the start page has a job:** a green thread shows that one line of the CV comes from the person's own words. Three sizes keep it fast.
- **The person confirms the facts before any writing:** they stay in control. A bar counts the facts that go into the CV, by the same rule as the server.
- **Two facts that disagree stand together at the top:** the person sees both and unticks the wrong one.
- **A click on a line of the CV shows its proof:** the person's own words, where they said them, and who checked the line.
- **No proof, no click:** if the page is not sure which words belong to a line, that line cannot be clicked. The page never guesses.
- **Delete stands apart from the download buttons, and asks first:** nothing is lost by a wrong tap.
- **Refused lines are shown, not hidden:** while the app works, they stand crossed out with the reason.
- **The login pass sits in a cookie that scripts cannot read:** that makes it much harder to steal.

## Tests

39 page tests pass. 24 of them came with the new look. The other 15 are unchanged, so they also show that the new look broke nothing.

The new look came in three parts, and all are done: first the frame, start, gap analysis and interview. Then your facts, and writing and checking. Last the CV with its proof, the score and the small pages.

The proof was also tried on the five CVs that the real AI wrote in evaluation v7. They have 72 clickable pieces, such as lines, headings and skills. Each one found its words.

Part 2 also fixed two older faults on the facts page:

- When the server refused the facts, or the connection was lost, everything the person had typed was gone. Now it stays in the boxes.
- The Enter key in a small box started the writing by accident. Now only the button starts it.

The first test on the live app showed four small things, and all are fixed:

- The review opened in the middle of the page. Now every new screen opens at its top.
- The CV said two things twice, in other words.
- A need showed "Missing" before the question about it was asked. Now it says "Not asked yet".
- One question gave its reason as if it spoke about the person, not to them.

A later test found a bigger one: after the button "Read this job", the page went blank in some browsers. One line in `App.tsx` passed a browser's reply on to React, and React stopped. Now that reply is ignored, and the page tests copy such a browser.

## Questions I may be asked

**How does the page know what to show?**
It asks the server for the stage, such as "interview" or "done".

**How does the proof work?**
The server already sends the verdict of each line, with the facts that the line uses, and the person's words for each fact. A click finds the verdict with the same text, then its facts, then the words. Employers, dates and degrees have no verdict, because code prints them straight from the facts. No AI is asked again.

**What if the internet drops?**
The page says so. Finished steps are saved on the server and can go on. On the facts page, the changes stay in the boxes until they are sent.

**What if a CV holds harmful code?**
It is shown as plain text and never runs.
