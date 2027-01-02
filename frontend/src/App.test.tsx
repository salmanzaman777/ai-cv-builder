// The pages against a stand-in for the API. The real API has its own tests in Python.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "./App";
import css from "./app.css?raw";
import type { Report, View } from "./types";

const score = (total: number) => ({
  total, matched: ["AWS"], missing: ["Clearance"],
  parts: { must_haves: 40, nice_to_haves: 10, sections: 10, length: 5, format: 5 },
  out_of: { must_haves: 60, nice_to_haves: 20, sections: 10, length: 5, format: 5 } });
const report: Report = {
  removed: ["Azure-certified leader."], score_before: score(42), score_after: score(78), weak_match: false, must_matched: 4, must_total: 5, pages: 1,
  changes: [{ type: "Moved", old: "Line 3 under Operations manager", new: "First line of that job", why: "It matters most for this job." }],
  side_by_side: [
    { section: "Experience", under: "Operations manager", kind: "changed", why: "The job asks for: Lead a team.", source: "",
      old: [{ text: "In charge of", mark: "removed" }, { text: "a team of 8", mark: "same" }],
      new: [{ text: "Led", mark: "added" }, { text: "a team of 8", mark: "same" }] },
    { section: "Experience", under: "Operations manager", kind: "same", why: "", source: "",
      old: [{ text: "Bills are printed on time", mark: "same" }], new: [{ text: "Bills are printed on time", mark: "same" }] }] };
const base: View = {
  id: "s1", path: "A", stage: "interview", role: "Cloud Manager", open_topics: 5, chat: [], weak_match: false, contact: { name: "Sana Sample" },
  question: { number: 1, of_up_to: 12, text: "What is your current job?", why: "Employers look for this first.", note: "" },
  gap_analysis: [{ id: "N1", need: "AWS", must_have: true, status: "missing", reason: "Not asked yet." }],
  facts: [{ id: "F1", kind: "duty", text: "I ran a shop", fixed: {}, where: "Question 1", confirmed: true, contradicts: "" },
          { id: "F2", kind: "personal", text: "Married", fixed: {}, where: "CV", confirmed: false, contradicts: "" }],
  report: null, document: null, letter: null };
const review: View = { ...base, stage: "review", question: null };
const done: View = { ...review, path: "B", stage: "done", report,
  document: { name: "Sana Sample", contact: ["sana@example.com"], sections: [
    { title: "Summary", entries: [{ heading: "", dates: "", lines: ["Shop manager."] }] },
    { title: "Experience", entries: [{ heading: "Manager, Example Shop", dates: "2020", lines: ["Ran a shop."] }] },
    { title: "Skills", entries: [{ heading: "", dates: "", lines: ["Excel"] }] }] } };
const activity = { stage: "done", steps: [{ who: "Writer", said: "Try 1: wrote 4 lines", agent: true, seconds: 3.2 }], letter_verdicts: [],
  verdicts: [{ claim: "Azure-certified leader.", fact_ids: ["F1"], supported: false, reason: "No certificate is mentioned.", by: "fact_checker", attempt: 1 }] };

type Answer = [number, unknown] | (() => [number, unknown] | Promise<[number, unknown]>);
let server: Record<string, Answer>;
let calls: { key: string; body: unknown }[];

beforeEach(() => {
  window.location.hash = "";
  calls = [];
  server = {
    "GET /auth/me": [401, { error: "no_token", message: "Please log in again." }],
    "POST /auth/guest": [200, { guest: true }],
    "GET /templates": [200, [{ id: "simple", title: "Simple", about: "Calm." }, { id: "modern", title: "Modern", about: "Green." }]],
    "GET /sessions/s1/activity": [200, activity] };
  window.scrollTo = vi.fn(async () => {}) as never; // new browsers answer with a promise
  vi.stubGlobal("fetch", async (path: string, options: RequestInit) => {
    const key = `${options.method} ${path}`;
    calls.push({ key, body: typeof options.body === "string" ? JSON.parse(options.body) : options.body });
    const found = server[key];
    if (!found) throw new Error(`No reply prepared for ${key}`);
    const [status, body] = typeof found === "function" ? await found() : found;
    return new Response(status === 204 ? null : JSON.stringify(body), { status });
  });
});
afterEach(() => vi.unstubAllGlobals());

const open = (hash: string) => { window.location.hash = hash; render(<App />); return userEvent.setup(); };
const sent = (key: string) => calls.filter((c) => c.key === key);

test("path A starts as a guest and opens the first question", async () => {
  server["POST /sessions"] = [201, base];
  server["GET /sessions/s1"] = [200, base];
  const user = open("/");
  await user.type(screen.getByLabelText(/Your name/), "Sana Sample");
  await user.type(screen.getByLabelText(/^The job description/), "Cloud Manager wanted");
  await user.click(screen.getByRole("button", { name: "Read this job" }));
  expect(await screen.findByRole("heading", { name: "What is your current job?" })).toBeInTheDocument();
  expect(screen.getByText("Not asked yet")).toBeInTheDocument();
  const form = sent("POST /sessions")[0].body as FormData;
  expect(form.get("name")).toBe("Sana Sample");
  expect(form.has("cv")).toBe(false);
  expect(calls.findIndex((c) => c.key === "POST /auth/guest")).toBeLessThan(calls.findIndex((c) => c.key === "POST /sessions"));
});

test("path B asks for a file and shows the gap analysis before the first question", async () => {
  server["GET /sessions/s1"] = [200, { ...base, path: "B", open_topics: 1 }];
  const user = open("/cv/s1");
  await user.click(await screen.findByRole("button", { name: "Answer 1 question" }));
  expect(screen.getByRole("heading", { name: "What is your current job?" })).toBeInTheDocument();
  window.location.hash = "/";
  await user.click(await screen.findByRole("radio", { name: /Optimize my CV/ }));
  expect(screen.getByLabelText(/^Your CV/)).toBeRequired();
});

test("an error from the API is shown and the answer stays in the box", async () => {
  server["GET /sessions/s1"] = [200, base];
  server["POST /sessions/s1/answers"] = [503, { error: "model_unavailable", message: "This is taking longer than usual." }];
  const user = open("/cv/s1");
  await user.type(await screen.findByLabelText("Your answer"), "I run a shop");
  await user.click(screen.getByRole("button", { name: "Send" }));
  expect(await screen.findByText("This is taking longer than usual.")).toBeInTheDocument();
  expect(screen.getByLabelText("Your answer")).toHaveValue("I run a shop");
});

test("answers carry the question number, and both short buttons work", async () => {
  server["GET /sessions/s1"] = [200, base];
  server["POST /sessions/s1/answers"] = () => [200, { ...base, question: { ...base.question, number: 2, text: "And before that?" } }];
  const user = open("/cv/s1");
  await user.click(await screen.findByRole("button", { name: "I don't have this" }));
  await screen.findByRole("heading", { name: "And before that?" });
  await user.click(screen.getByRole("button", { name: "That is enough" }));
  await waitFor(() => expect(sent("POST /sessions/s1/answers")).toHaveLength(2));
  expect(sent("POST /sessions/s1/answers").map((c) => c.body)).toEqual([
    { question: 1, answer: "I don't have this.", enough: false }, { question: 2, answer: "", enough: true }]);
});

test("a new screen opens at its top", async () => {
  const up = vi.spyOn(window, "scrollTo");
  server["GET /sessions/s1"] = [200, base];
  server["POST /sessions/s1/answers"] = [200, review];
  const user = open("/cv/s1");
  const enough = await screen.findByRole("button", { name: "That is enough" });
  up.mockClear();
  await user.click(enough);
  await screen.findByRole("button", { name: "Generate my CV" });
  expect(up).toHaveBeenCalledWith(0, 0);
});

test("the review sends only what was changed, and nothing personal is ticked", async () => {
  server["GET /sessions/s1"] = [200, review];
  server["POST /sessions/s1/cv"] = [201, done];
  const user = open("/cv/s1");
  expect(await screen.findByRole("checkbox", { name: "Keep: Married" })).not.toBeChecked();
  const box = screen.getByRole("textbox", { name: "What you did" });
  await user.clear(box);
  await user.type(box, "I ran two shops");
  await user.type(screen.getByLabelText(/One fact on each line/), "I speak Urdu");
  await user.click(screen.getByRole("button", { name: "Generate my CV" }));
  expect(await screen.findByRole("heading", { name: "Your CV is ready" })).toBeInTheDocument();
  const body = sent("POST /sessions/s1/cv")[0].body as { facts: unknown; added: string[]; contact: { name: string } };
  expect(body.facts).toEqual([{ id: "F1", confirmed: true, text: "I ran two shops" }, { id: "F2", confirmed: false }]);
  expect(body.added).toEqual(["I speak Urdu"]);
  expect(body.contact.name).toBe("Sana Sample");
});

test("a refused review comes back with the reason and the edits are not lost on the server", async () => {
  server["GET /sessions/s1"] = [200, review];
  server["POST /sessions/s1/cv"] = [422, { error: "choose_one", message: "Two of your facts disagree." }];
  const user = open("/cv/s1");
  await user.click(await screen.findByRole("button", { name: "Generate my CV" }));
  expect(await screen.findByText("Two of your facts disagree.")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Is this right?" })).toBeInTheDocument();
});

test("work that stopped can be continued", async () => {
  server["GET /sessions/s1"] = [200, { ...review, stage: "stopped" }];
  server["GET /sessions/s1/activity"] = [200, { ...activity, stage: "stopped" }];
  server["POST /sessions/s1/continue"] = [200, done];
  const user = open("/cv/s1");
  await user.click(await screen.findByRole("button", { name: "Continue" }));
  expect(await screen.findByRole("heading", { name: "Your CV is ready" })).toBeInTheDocument();
});

test("results: score, marked words, verdicts and the chosen design in the file address", async () => {
  server["GET /sessions/s1"] = [200, done];
  const user = open("/cv/s1");
  await user.click(await screen.findByRole("radio", { name: /Modern/ }));
  expect(screen.getByRole("link", { name: "PDF" })).toHaveAttribute("href", "/sessions/s1/cv.pdf?template=modern");
  const titles = within(screen.getByRole("article")).getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
  expect(titles).toEqual(["Summary", "Skills", "Experience"]);
  await user.click(screen.getByRole("tab", { name: "Score" }));
  expect(screen.getByText("42")).toBeInTheDocument();
  await user.click(screen.getByRole("tab", { name: "Changes" }));
  expect(screen.getByText("In charge of").tagName).toBe("DEL");
  expect(screen.getByText("Led").tagName).toBe("INS");
  await user.click(screen.getByRole("checkbox", { name: "Show only what changed" }));
  expect(screen.queryByText("Bills are printed on time")).not.toBeInTheDocument();
  await user.click(screen.getByRole("tab", { name: "Activity" }));
  expect(screen.getByText("Refused")).toBeInTheDocument();
});

test("a cover letter is written on request and then offered as a file", async () => {
  server["GET /sessions/s1"] = [200, done];
  server["POST /sessions/s1/letter"] = [201, { ...done, letter: { paragraphs: ["Dear Hiring Manager,", "I ran a shop."], removed: [] } }];
  const user = open("/cv/s1");
  await user.click(await screen.findByRole("tab", { name: "Cover letter" }));
  await user.click(screen.getByRole("button", { name: "Write my cover letter" }));
  expect(await screen.findByText("Dear Hiring Manager,")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Letter as PDF" })).toHaveAttribute("href", "/sessions/s1/letter.pdf?template=simple");
});

test("a letter that is still being written after a reload appears by itself", async () => {
  let looks = 0;
  server["GET /sessions/s1"] = () => [200, looks++ ? { ...done, letter: { paragraphs: ["Dear Hiring Manager,"], removed: [] } } : { ...done, stage: "working" }];
  const user = open("/cv/s1");
  await user.click(await screen.findByRole("tab", { name: "Cover letter" }));
  expect(await screen.findByText("Dear Hiring Manager,")).toBeInTheDocument();
});

test("text from a CV is shown as text and never run", async () => {
  const nasty = "<img src=x onerror=alert(1)>";
  server["GET /sessions/s1"] = [200, { ...review, facts: [{ ...review.facts[0], kind: "duty", where: nasty }] }];
  open("/cv/s1");
  expect(await screen.findByText(`From: ${nasty}`)).toBeInTheDocument();
  expect(document.querySelector("img")).toBeNull();
});

test("sign-up opens the list, and log-out ends it", async () => {
  server["POST /auth/signup"] = () => { server["GET /auth/me"] = [200, { guest: false }]; return [201, { guest: false }]; };
  server["GET /sessions"] = [200, [{ id: "s1", path: "B", created_at: "2026-12-31T09:00:00+00:00", role: "Cloud Manager", stage: "done", score: 78 }]];
  server["POST /auth/logout"] = [204, null];
  const user = open("/account");
  await user.click(await screen.findByRole("button", { name: "I am new here" }));
  await user.type(screen.getByLabelText("Email"), "sana@example.com");
  await user.type(screen.getByLabelText(/^Password/), "seven green kites");
  await user.click(screen.getByRole("button", { name: "Open my account" }));
  expect(await screen.findByRole("link", { name: "Cloud Manager" })).toHaveAttribute("href", "#/cv/s1");
  await user.click(screen.getByRole("button", { name: "Log out" }));
  expect(await screen.findByRole("link", { name: "Log in" })).toBeInTheDocument();
});

test("a session of someone else looks like nothing, and an old token leads to the login", async () => {
  server["GET /sessions/s1"] = [404, { error: "not_found", message: "I cannot find this session." }];
  open("/cv/s1");
  expect(await screen.findByRole("heading", { name: "Nothing here" })).toBeInTheDocument();
  server["GET /sessions/s2"] = [401, { error: "no_token", message: "Please log in again." }];
  window.location.hash = "/cv/s2";
  expect(await screen.findByRole("heading", { name: "Please log in" })).toBeInTheDocument();
});

test("a lost connection says so in plain words", async () => {
  server["GET /sessions/s1"] = () => { throw new TypeError("Failed to fetch"); };
  open("/cv/s1");
  expect(await screen.findByText(/The connection was lost/)).toBeInTheDocument();
});

/** Where the light for the next step is. There is never more than one. */
const light = () => {
  const found = document.querySelectorAll(".sweep");
  expect(found).toHaveLength(1);
  return found[0].closest("label, button, [role=button]")?.textContent;
};

test("the light on the start page shows the first thing that is still missing", async () => {
  const user = open("/");
  expect(light()).toMatch(/^The job description/);
  await user.type(screen.getByLabelText(/^The job description/), "Cloud Manager wanted");
  expect(light()).toMatch(/^Your name/);
  await user.type(screen.getByLabelText(/Your name/), "Sana Sample");
  expect(light()).toBe("Read this job");
  await user.click(screen.getByRole("radio", { name: /Optimize my CV/ }));
  expect(light()).toMatch(/^Your CV/);
  await user.upload(screen.getByLabelText(/^Your CV/), new File(["I ran a shop"], "cv.txt", { type: "text/plain" }));
  expect(light()).toBe("Read this job");
});

test("the light in the interview moves from the answer to the Send button", async () => {
  server["GET /sessions/s1"] = [200, base];
  const user = open("/cv/s1");
  const answer = await screen.findByLabelText("Your answer");
  expect(answer.parentElement!.querySelector(".sweep")).not.toBeNull();
  await user.type(answer, "I run a shop");
  expect(light()).toBe("Send");
});

test("the five steps show where the person is", async () => {
  server["GET /sessions/s1"] = [200, base];
  open("/cv/s1");
  const way = await screen.findByRole("list", { name: "Your way to the CV" });
  const steps = within(way).getAllByRole("listitem");
  expect(steps.map((s) => s.textContent)).toEqual(["Job ad", "Interview", "Your facts", "Writing and checking", "Your CV"]);
  expect(steps.filter((s) => s.getAttribute("aria-current") === "step").map((s) => s.textContent)).toEqual(["Interview"]);
});

test("older answers stand below, the newest first, and the needs are counted", async () => {
  const chat = [{ question: "First?", answer: "One", saved: [] }, { question: "Second?", answer: "Two", saved: ["F1"] }];
  const needs = [{ ...base.gap_analysis[0], status: "matched", reason: "Uses it daily" }, { ...base.gap_analysis[0], id: "N2", need: "SQL" }];
  server["GET /sessions/s1"] = [200, { ...base, chat, gap_analysis: needs }];
  open("/cv/s1");
  const older = await screen.findByRole("list", { name: "Your answers so far" });
  expect(within(older).getAllByRole("listitem").map((i) => i.textContent)).toEqual(["Second?TwoSaved 1 fact", "First?One"]);
  expect(screen.getByRole("heading", { name: "You show 1 of 2 needs" })).toBeInTheDocument();
});

test("the bar on the facts page counts what goes into the CV", async () => {
  server["GET /sessions/s1"] = [200, review];
  const user = open("/cv/s1");
  await screen.findByRole("button", { name: "Generate my CV" });
  const bar = screen.getByRole("status");
  expect(bar).toHaveTextContent("1 fact kept, 1 left out");
  await user.click(screen.getByRole("checkbox", { name: "Keep: Married" }));
  await user.type(screen.getByLabelText(/One fact on each line/), "I speak Urdu{Enter}{Enter}I speak English");
  expect(bar).toHaveTextContent("4 facts kept, 0 left out");
  await user.clear(screen.getByRole("textbox", { name: "What you did" })); // the server leaves out an empty fact too
  expect(bar).toHaveTextContent("3 facts kept, 1 left out");
});

test("two facts that disagree stand together, and the light waits there until one is left out", async () => {
  const facts = [review.facts[0], review.facts[1], { ...review.facts[0], id: "F3", text: "I ran two shops", contradicts: "F1" }];
  server["GET /sessions/s1"] = [200, { ...review, facts }];
  const user = open("/cv/s1");
  const pair = await screen.findByRole("region", { name: "Which one is right?" });
  expect(within(pair).getAllByRole("checkbox").map((c) => c.getAttribute("aria-label"))).toEqual(["Keep: I ran a shop", "Keep: I ran two shops"]);
  expect(screen.getAllByRole("checkbox")).toHaveLength(3); // no fact stands on the page twice
  light();
  expect(pair.querySelector(".sweep")).not.toBeNull();
  await user.click(within(pair).getByRole("checkbox", { name: "Keep: I ran a shop" }));
  expect(light()).toBe("Generate my CV");
});

test("what the person typed is still there when the server refuses the facts", async () => {
  server["GET /sessions/s1"] = [200, review];
  server["POST /sessions/s1/cv"] = [422, { error: "choose_one", message: "Two of your facts disagree." }];
  const user = open("/cv/s1");
  await user.type(await screen.findByRole("textbox", { name: "What you did" }), " for two years");
  await user.type(screen.getByLabelText(/One fact on each line/), "I speak Urdu");
  await user.click(screen.getByRole("button", { name: "Generate my CV" }));
  expect(await screen.findByText("Two of your facts disagree.")).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: "What you did" })).toHaveValue("I ran a shop for two years");
  expect(screen.getByLabelText(/One fact on each line/)).toHaveValue("I speak Urdu");
});

test("a lost connection on the facts page loses nothing, and the facts can be sent again", async () => {
  let online = true;
  const gone = () => { throw new TypeError("Failed to fetch"); };
  server["GET /sessions/s1"] = () => (online ? [200, review] : gone());
  server["POST /sessions/s1/cv"] = () => (online ? [201, done] : gone());
  const user = open("/cv/s1");
  await user.type(await screen.findByRole("textbox", { name: "What you did" }), " for two years");
  online = false;
  await user.click(screen.getByRole("button", { name: "Generate my CV" }));
  expect(await screen.findByText(/The connection was lost/)).toBeInTheDocument();
  await waitFor(() => expect(sent("GET /sessions/s1")).toHaveLength(2));
  expect(screen.getByRole("textbox", { name: "What you did" })).toHaveValue("I ran a shop for two years");
  online = true;
  await user.click(screen.getByRole("button", { name: "Generate my CV" }));
  expect(await screen.findByRole("heading", { name: "Your CV is ready" })).toBeInTheDocument();
});

test("the Enter key in a small box on the facts page does not start the writing", async () => {
  server["GET /sessions/s1"] = [200, review];
  server["POST /sessions/s1/cv"] = [201, done];
  const user = open("/cv/s1");
  await user.type(await screen.findByRole("textbox", { name: "Name" }), "r{Enter}");
  expect(sent("POST /sessions/s1/cv")).toHaveLength(0);
  expect(screen.getByRole("textbox", { name: "Name" })).toHaveValue("Sana Sampler");
});

test("work that stopped does not say that it goes on", async () => {
  server["GET /sessions/s1"] = [200, { ...review, stage: "stopped" }];
  server["GET /sessions/s1/activity"] = [200, { ...activity, stage: "stopped" }];
  open("/cv/s1");
  expect(await screen.findByText(/The work stopped/)).toBeInTheDocument();
  expect(light()).toBe("Continue");
  expect(screen.queryByText(/The work goes on/)).not.toBeInTheDocument();
});

test("a job is fixed in its own boxes, and each box holds one line", async () => {
  const job = { ...review.facts[0], id: "F3", kind: "job", text: "Manager at Example Shop", fixed: { title: "Manager", employer: "Example Shop", start: "2020", end: "" } };
  server["GET /sessions/s1"] = [200, { ...review, facts: [job] }];
  server["POST /sessions/s1/cv"] = [201, done];
  const user = open("/cv/s1");
  await user.type(await screen.findByRole("textbox", { name: "Title" }), "{Enter}of two shops");
  await user.type(screen.getByRole("textbox", { name: "To" }), "2022");
  await user.click(screen.getByRole("button", { name: "Generate my CV" }));
  const body = sent("POST /sessions/s1/cv")[0].body as { facts: unknown };
  expect(body.facts).toEqual([{ id: "F3", confirmed: true, fixed: { title: "Manager of two shops", employer: "Example Shop", start: "2020", end: "2022" } }]);
});

test("the wait shows the steps after the interview, and the latest verdict of each line", async () => {
  const step = (who: string, said: string) => ({ who, said, agent: true, seconds: 1 });
  const verdict = (claim: string, supported: boolean, attempt: number, reason = "") => ({ claim, supported, attempt, reason, fact_ids: ["F1"], by: "fact_checker" });
  server["GET /sessions/s1"] = [200, { ...review, stage: "working" }];
  server["GET /sessions/s1/activity"] = [200, { stage: "working", letter_verdicts: [],
    steps: [step("Job analyst", "3 must-haves"), step("Interviewer", "Question 1: saved 1 fact"), step("Writer", "Try 1: wrote 2 lines"), step("Fact-Checker", "Refused 2 of 2 lines")],
    verdicts: [verdict("Ran a shop.", false, 1, "Not sure."), verdict("Azure-certified leader.", false, 1, "No certificate is mentioned."), verdict("Ran a shop.", true, 2)] }];
  open("/cv/s1");
  expect(await screen.findByRole("heading", { name: "1 line passed, 1 refused" })).toBeInTheDocument();
  const steps = screen.getByRole("list", { name: "Finished steps" });
  expect(within(steps).getAllByRole("listitem").map((i) => i.querySelector("b")!.textContent)).toEqual(["Fact-Checker", "Writer"]);
  const lines = screen.getByRole("list", { name: "Lines checked" });
  expect(within(lines).getAllByRole("listitem")).toHaveLength(2);
  expect(within(lines).getByText("Azure-certified leader.").tagName).toBe("DEL");
  expect(within(lines).getByText("No certificate is mentioned.")).toBeInTheDocument();
  expect(within(lines).getByText("Ran a shop.").tagName).not.toBe("DEL");
});

/** A finished CV in which each line can be traced: two jobs that share one line, a degree, skills and languages. */
const said = (id: string, kind: string, text: string, quote: string, more = {}) =>
  ({ id, kind, text, quote, fixed: {}, under: "", where: "Question 1", confirmed: true, contradicts: "", ...more });
const fine = (claim: string, fact_ids: string[], by = "fact_checker", supported = true) => ({ claim, fact_ids, by, supported, reason: "", attempt: 1 });
const entry = (lines: string[], heading = "", dates = "") => ({ heading, dates, lines });
const traced = {
  ...done,
  facts: [
    said("F1", "job", "Manager at Example Shop", "I am manager at Example Shop", { fixed: { title: "manager", employer: "Example Shop" } }),
    said("F2", "job", "Clerk at Example Mill", "Before that I was a clerk at Example Mill", { fixed: { title: "Clerk", employer: "Example Mill" } }),
    said("F3", "duty", "Count the stock", "I count all the stock on Mondays", { under: "F1", where: "Question 4" }),
    said("F4", "duty", "Counted the stock", "At the mill I counted <b>every</b> box", { under: "F2", where: "CV" }),
    said("F5", "skill", "Excel", "I use Excel daily"), said("F6", "skill", "Word", "and Word for letters"),
    said("F7", "language", "Urdu", "I speak Urdu and English"), said("F8", "language", "English", "I speak Urdu and English"),
    said("F9", "education", "BCom", "BCom, Example College", { fixed: { name: "BCom", place: "Example College" }, where: "Your review" })],
  document: { name: "Sana Sample", contact: [], sections: [
    { title: "Summary", entries: [entry(["Shop manager. Skilled in Excel."])] },
    { title: "Experience", entries: [entry(["Counted stock.", "Won a prize."], "Manager, Example Shop"), entry(["Counted stock."], "Clerk, Example Mill")] },
    { title: "Education", entries: [entry([], "BCom, Example College", "2020")] },
    { title: "Skills", entries: [entry(["Excel, Word"])] },
    { title: "Languages", entries: [entry(["Urdu, English"])] }] } };
const verdicts = [fine("Shop manager.", ["F1"]), fine("Skilled in Excel.", ["F5"]), fine("Counted stock.", ["F3"]), fine("Counted stock.", ["F4"], "code"),
  fine("Won a prize.", ["F3"], "fact_checker", false), fine("Excel.", ["F5"]), fine("Word", ["F6"])];
const openTraced = async () => {
  server["GET /sessions/s1"] = [200, traced];
  server["GET /sessions/s1/activity"] = [200, { ...activity, verdicts }];
  const user = open("/cv/s1");
  await screen.findAllByRole("button", { name: "Counted stock." });
  return { user, panel: screen.getByRole("complementary"), line: (name: string, n = 0) => screen.getAllByRole("button", { name })[n] };
};

test("a click on a line shows the words behind it, and the same line in another job shows other words", async () => {
  const { user, panel, line } = await openTraced();
  await user.click(line("Counted stock."));
  expect(panel).toHaveTextContent("I count all the stock on Mondays");
  expect(panel).toHaveTextContent("Your answer to question 4");
  expect(panel).toHaveTextContent("The Fact-Checker");
  expect(line("Counted stock.")).toHaveAttribute("aria-expanded", "true");
  await user.click(line("Counted stock.", 1));
  expect(panel).toHaveTextContent("At the mill I counted <b>every</b> box"); // shown as text, never run
  expect(panel).toHaveTextContent("Your old CV");
  expect(panel).not.toHaveTextContent("Mondays");
  expect(panel).not.toHaveTextContent("The Fact-Checker"); // code checked this one alone
  await user.click(screen.getByRole("button", { name: "Close" }));
  expect(panel).not.toHaveTextContent("At the mill");
});

test("the proof also opens with the keyboard, and after Close the keyboard is back on the line", async () => {
  const { user, panel, line } = await openTraced();
  line("Word").focus();
  await user.keyboard("{Enter}");
  expect(panel).toHaveTextContent("and Word for letters");
  await user.click(screen.getByRole("button", { name: "Close" }));
  expect(line("Word")).toHaveFocus();
});

test("a line without proof cannot be clicked", async () => {
  await openTraced();
  expect(screen.getByText("Won a prize.")).toBeInTheDocument(); // its only verdict says no
  expect(screen.queryByRole("button", { name: "Won a prize." })).not.toBeInTheDocument();
});

test("sentences, skills, languages and headings each show their own words", async () => {
  const { user, panel, line } = await openTraced();
  for (const [name, words] of [["Shop manager.", "I am manager at Example Shop"], ["Skilled in Excel.", "I use Excel daily"], ["Word", "and Word for letters"],
    ["English", "I speak Urdu and English"], ["Manager, Example Shop", "I am manager at Example Shop"], ["BCom, Example College", "BCom, Example College"]]) {
    await user.click(line(name));
    expect(panel).toHaveTextContent(words);
  }
  expect(panel).toHaveTextContent("The Writer cannot change it");
  expect(panel).toHaveTextContent("What you wrote on the page Your facts");
});

test("without a job, the light stands on the first line that has a proof", async () => {
  server["GET /sessions/s1"] = [200, { ...traced, document: { ...traced.document, sections: traced.document.sections.filter((s) => s.title !== "Experience") } }];
  server["GET /sessions/s1/activity"] = [200, { ...activity, verdicts }];
  open("/cv/s1");
  await screen.findByRole("button", { name: "Shop manager." });
  expect(light()).toBe("Shop manager.");
});

test("the light stands on the first line of the first job, and after one click it moves to the PDF", async () => {
  const { user, line } = await openTraced();
  expect(light()).toBe("Counted stock.");
  await user.click(line("Word"));
  light();
  expect(screen.getByRole("link", { name: "PDF" }).querySelector(".sweep")).not.toBeNull();
});

test("the score has a bar for each part that counts", async () => {
  const none = { ...score(78), parts: { ...score(78).parts, nice_to_haves: 0 }, out_of: { ...score(78).out_of, nice_to_haves: 0 } };
  server["GET /sessions/s1"] = [200, { ...done, report: { ...report, score_after: none } }];
  const user = open("/cv/s1");
  await user.click(await screen.findByRole("tab", { name: "Score" }));
  expect(screen.getAllByRole("meter").map((m) => m.getAttribute("aria-label"))).toEqual(["Must-haves", "Sections", "Length", "Format"]);
  expect(screen.getByRole("meter", { name: "Must-haves" })).toHaveAttribute("value", "40");
  expect(screen.getByRole("meter", { name: "Must-haves" })).toHaveAttribute("max", "60");
});

test("nothing is deleted before the person says yes", async () => {
  server["GET /sessions/s1"] = [200, done];
  server["DELETE /sessions/s1"] = [204, null];
  const user = open("/cv/s1");
  await user.click(await screen.findByRole("button", { name: "Delete this CV" }));
  await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Keep it" }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(sent("DELETE /sessions/s1")).toHaveLength(0);
  await user.click(screen.getByRole("button", { name: "Delete this CV" }));
  await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Yes, delete it" }));
  await waitFor(() => expect(sent("DELETE /sessions/s1")).toHaveLength(1));
  expect(await screen.findByRole("button", { name: "Read this job" })).toBeInTheDocument();
});

test("when a CV cannot be deleted, the page says so, also beside a letter", async () => {
  server["GET /sessions/s1"] = [200, { ...done, letter: { paragraphs: ["Dear Hiring Manager,"], removed: [] } }];
  server["DELETE /sessions/s1"] = [503, { error: "busy", message: "The server is busy. Try again." }];
  const user = open("/cv/s1");
  await user.click(await screen.findByRole("tab", { name: "Cover letter" }));
  await user.click(screen.getByRole("button", { name: "Delete this CV" }));
  await user.click(screen.getByRole("button", { name: "Yes, delete it" }));
  expect(await screen.findByText("The server is busy. Try again.")).toBeInTheDocument();
});

test("the list of CVs asks first and names the CV, and the account has its own question", async () => {
  server["GET /auth/me"] = [200, { guest: false }];
  server["GET /sessions"] = [200, [{ id: "s1", path: "B", created_at: "2026-12-31T09:00:00+00:00", role: "Cloud Manager", stage: "done", score: 78 }]];
  server["DELETE /sessions/s1"] = [204, null];
  const user = open("/mine");
  await user.click(await screen.findByRole("button", { name: "Delete my account and everything in it" }));
  expect(screen.getByRole("dialog")).toHaveTextContent("all your CVs and your account");
  await user.click(screen.getByRole("button", { name: "Keep it" }));
  await user.click(screen.getByRole("button", { name: "Delete Cloud Manager" }));
  expect(screen.getByRole("dialog")).toHaveTextContent("Cloud Manager");
  await user.click(screen.getByRole("button", { name: "Yes, delete it" }));
  await waitFor(() => expect(calls.filter((c) => c.key.startsWith("DELETE")).map((c) => c.key)).toEqual(["DELETE /sessions/s1"]));
});

/** How clearly a colour stands out from another: 1 is not at all, 21 is black on white. Small text needs 4.5, a thick line 3. */
const contrast = (a: string, b: string) => {
  const light = (name: string) => {
    const hex = css.match(new RegExp(`--${name}: #([0-9a-f]{6})`))![1];
    const [r, g, blue] = [0, 2, 4].map((n) => parseInt(hex.slice(n, n + 2), 16) / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * blue + 0.05;
  };
  return Math.max(light(a), light(b)) / Math.min(light(a), light(b));
};

test("every colour for text can be read on the colour behind it", () => {
  const pairs = ["white on blue", "white on blue-dark", "ink on white", "soft on white", "soft on desk", "soft on blue-soft", "blue-text on white", "blue-text on desk", "blue-text on blue-soft",
    "green-text on white", "green-text on green-soft", "red on white", "red on red-soft", "ink on amber-soft", "on-black on black", "quiet-on-black on black", "blue-bright on black",
    "green-on-black on black", "red-on-black on black"];
  const weak = pairs.filter((pair) => contrast(...(pair.split(" on ") as [string, string])) < 4.5);
  expect(weak).toEqual([]);
  expect(contrast("edge", "white")).toBeGreaterThan(3); // the border of a box
});

test("the picture on the start page comes in three sizes and has words for people who cannot see it", () => {
  open("/");
  const picture = screen.getByRole("img", { name: /finished CV on a tablet/ });
  expect(picture.getAttribute("srcset")!.split(",").map((size) => size.trim().split(" ")[1])).toEqual(["900w", "1600w", "2400w"]);
  expect(picture).toHaveAttribute("width"); // so the page does not jump while it loads
});
