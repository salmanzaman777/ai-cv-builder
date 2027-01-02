# New look: the design

Claude drew three directions. I chose this one, and I asked for the blue and for the shimmer. I approved the design on 2 January 2027, before anything was built. When I saw the first pages, I asked for a lighter blue, a ring of light around everything that can be used, and a better layout. Then I asked for the photo from the title page of my plan on the first screen. This page shows the new state.

## Why

The pages work, but they look plain. The best idea of the app is hidden in the last tab: every line of the CV comes from the person's own words.

The new pages must be:

- **calm and sharp,** like the app of a big consulting firm
- **easy:** one clear thing to do on each screen
- **interactive:** each movement shows something that really happened
- **small in code,** so that I can explain every part

## Three directions

| Direction | Good | Bad | |
|---|---|---|---|
| A: Black stage | Calm, strong, shows the main idea at once | Needs care on phones | **Chosen** |
| B: White guide | Very easy to follow | Looks like many other apps | |
| C: Dark cockpit | Shows the agents well | Long dark pages tire the eyes | |

## What must stay the same

- The agents, prompts, limits, score and server. So my test results stay valid.
- The names of all headings, buttons and tabs that the tests use. So the 15 page tests stay as they are and prove that nothing broke.
- No new library. No name, logo or sign of another company. The colours and the round buttons follow the public website of a big consulting firm. Its logo, its pictures and its circles are not used.
- Everything works with the keyboard, on a phone 360 pixels wide, and without movement for people who switch it off.

## The look

| Part | Choice |
|---|---|
| Top of every screen | Black `#000000` with a soft teal and green light on the right, large light letters |
| Work area | White cards with a soft shadow on light grey `#f5f6f6`, text in black and grey `#53565a` |
| Blue: "you can act here" or "you are here" | `#007cb0` for the main button and the chosen option, `#0076a8` for links, `#00a3e0` on black for the current step |
| Green: "done" or "proved" | `#43b02a` for ticks, needs that are met and the link from a line to its words, `#86bc25` on black, `#046a38` for small text. Only the Modern CV design has its own green, the same as its PDF |
| Trouble | `#b3261e` on white, `#ffb199` on black |
| Letters | One family, Hanken Grotesk, free to use. One file replaces three |
| Shapes | Round buttons and tabs, cards and boxes with small round corners |

Every text has a contrast of at least 4.5 to 1, so it is easy to read. A test checks this for each pair of colours.

I asked for a blue that is 20% lighter. Measured, that is too light for white letters on a button (4.3 to 1). `#007cb0` is 15% lighter and passes with 4.7. The bright blue `#00a3e0` is 48% lighter and stands where no white letters are needed.

## The ring of light

One ring in blue, teal and green. It has three jobs:

- **You can use this.** Every button, tab, box and menu link gets the ring under the mouse or the keyboard.
- **Here is your next step.** The ring comes by itself, with a soft light inside. Only one place at a time has it.
- **The app is working.** The ring around the pressed button turns until the work is finished.

For the first two jobs, it turns three times in less than 5 seconds, and then rests. So it never disturbs somebody who is writing.

| Screen | Where the light goes |
|---|---|
| Start | The old CV if it is needed, then the job, then the name, then the button |
| Interview | The answer, then "Send" as soon as something is written |
| Your facts | Two facts that disagree, if there are any. Then "Generate my CV" |
| Writing and checking | The line "Working on the next step" |
| Your CV | The first line under a job, until the first click. Then the button "PDF" |

Code decides what is next. People who switch off movement see the ring without the turning.

## The screens

| Screen | What is new |
|---|---|
| Every CV screen | Five steps at the top: Job ad, Interview, Your facts, Writing and checking, Your CV. A phone shows five bars and the name of the current step |
| Start | The photo from my plan shows what the app makes: a finished CV and a letter. A green thread goes from "Checked against Sana's own words" to one line of that CV. The form lies on the lower edge of the photo. Below it, an example shows the words behind that same line, then time, files and privacy |
| Gap analysis | The needs of the job with a bar that shows how many are met |
| Interview | The question stands large on black. One box below it holds the answer and its buttons. The list of needs stays in view, and its bar fills when an answer shows a need. Older answers stay below |
| Your facts | One row for each fact: keep it or not, the words, where they came from. Facts that disagree stand together at the top. A black bar at the bottom counts the facts kept and left out |
| Writing and checking | All black. Left: each finished step, the newest first. Right: each checked line with its latest verdict, and refused lines crossed out with the reason |
| Your CV | Click a line, and a panel shows the person's own words. The three designs, PDF, Word and Share stay. Delete stands at the end of the page, away from the download buttons. The preview uses the letters of the real file |
| Score | One large number, and a bar for each part that counts for this job |
| Changes, letter, activity, my CVs, login | The same content in the new style |
| Delete | The app's own question window instead of the browser's grey one |

## The photo

- **It explains the idea.** The marked line on the tablet is the line in the example below the form. So the photo is not only decoration.
- **It is light.** The original has 2,490 KB. The page has three sizes with 33, 67 and 112 KB, and the browser takes the one that fits the screen.
- **The words stay easy to read.** The photo fades into black behind them. On seven screen sizes, the weakest spot has a contrast of 5.7 to 1 for small text and 4.5 to 1 for the large headline.
- **A phone gets its own order:** photo, headline, form. The thread is left out there, because the line would be too small.
- **Nobody is left out.** The photo has a description for people who cannot see it. Sana is an invented person, and the page says so.

## Click a line, see the proof

1. The page already gets three lists from the server: the lines with their verdicts, the facts, and the person's words for each fact.
2. A click on a line finds its verdict, then the facts of that verdict.
3. The panel shows the person's words, where they were said, and who checked the line.

Four rules keep it honest:

- The text of the line must be the same as in the verdict. Only the summary and the skills, which join several lines, may contain several verdicts.
- Employers, dates, degrees and languages have no verdict, because code prints them straight from the facts. The panel says exactly that.
- If the page finds no proof, the line cannot be clicked. The panel never guesses.
- The words are shown as plain text and never run.

## The code

- `app.css` is written again. All colours stand in its first lines. One rule makes the ring for everything: the border is a round gradient, and only its angle moves.
- `parts/Stage.tsx` is new: the black top with the five steps, for every screen.
- `parts/Small.tsx` gets the light: one small element that is placed where the next step is.
- `parts/Proof.tsx` is new: finds and shows the proof of a line.
- `parts/Ask.tsx` is new: the question window before something is deleted.
- The other screens keep their work and change only their layout.
- The browser does the rest by itself: `<dialog>` for the window, `<meter>` for the bars, and one short fade when a new question comes.
- On a computer, the panel stands next to the clicked line. An old browser shows it at the top. On a phone, it opens from below.

## Tests

- The 15 page tests stay as they are.
- New tests come first: the light stands on the right place, every colour can be read, a click shows the right words, a line without proof cannot be clicked, the steps show the right place, the counter counts, and Delete asks first. All of this is built and passes.
- I look at every screen at 360, 768 and 1440 pixels, with invented people.

## Not now

A switch for dark mode, more CV designs, and the proof panel for the cover letter.

## Order of the work

Three commits in one pull request, so the live app changes only once:

1. The frame, start, gap analysis and interview
2. Your facts, and writing and checking
3. Your CV with the proof panel, score, and the small pages
