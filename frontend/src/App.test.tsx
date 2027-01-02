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
  return found[0].closest("label, button")?.textContent;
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
