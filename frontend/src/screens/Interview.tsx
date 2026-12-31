import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api } from "../api";
import { useWork } from "../hooks";
import { Gaps, Problem } from "../parts/Small";
import type { View } from "../types";

const DONT_HAVE = "I don't have this.";

/** Screen 2: one question at a time. The gap table fills up beside it. */
export function Interview({ view, onView }: { view: View; onView: (view: View) => void }) {
  const question = view.question!;
  const [answer, setAnswer] = useState("");
  const { busy, problem, run } = useWork();
  const box = useRef<HTMLTextAreaElement>(null);
  const now = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (view.chat.length) now.current?.scrollIntoView?.({ block: "center" });
    box.current?.focus({ preventScroll: true });
  }, [question.number, view.chat.length]);
  useEffect(() => {
    if (!box.current) return;
    box.current.style.height = "auto";
    box.current.style.height = `${box.current.scrollHeight + 2}px`;
  }, [answer]);

  const send = (text: string, enough = false) => run(async () => {
    onView(await api.answer(view.id, question.number, text, enough));
    setAnswer("");
  });
  const submit = (event: FormEvent) => { event.preventDefault(); void send(answer); };
  // Enter sends on a computer. Phones keep Enter as a new line.
  const keys = (event: KeyboardEvent) => {
    if (event.key === "Enter" && !event.shiftKey && window.matchMedia?.("(pointer: fine)").matches) {
      event.preventDefault();
      if (!busy) void send(answer);
    }
  };

  return (
    <div className="two">
      <section className="chat" aria-label="Interview">
        <p className="crumb">{view.role || "Your interview"}</p>
        {view.chat.map((c, n) => (
          <div className="turn" key={n}>
            <p className="asked">{c.question}</p>
            <p className="said">{c.answer}</p>
            {c.saved.length > 0 && <p className="saved">Saved {c.saved.length} fact{c.saved.length === 1 ? "" : "s"}</p>}
          </div>
        ))}
        <div className="now" ref={now} aria-live="polite">
          {question.note && <p className="hint">{question.note}</p>}
          <p className="count">Question {question.number} of up to {question.of_up_to}</p>
          <h1>{question.text}</h1>
          {question.why && <p className="why">Why I ask: {question.why}</p>}
        </div>
        <Problem text={problem} />
        <form className="answer" onSubmit={submit}>
          <label className="hidden" htmlFor="answer">Your answer</label>
          <textarea id="answer" ref={box} rows={3} maxLength={2000} placeholder="Type your answer" value={answer}
            onChange={(e) => setAnswer(e.target.value)} onKeyDown={keys} readOnly={busy} />
          <div className="row">
            <button type="button" className="plain" disabled={busy} onClick={() => send(DONT_HAVE)}>I don't have this</button>
            <button type="button" className="plain" disabled={busy} onClick={() => send("", true)}>That is enough</button>
            <button className="button" disabled={busy}>{busy ? "Reading…" : "Send"}</button>
          </div>
        </form>
      </section>
      <aside className="side">
        <details className="card" open><summary><h2>Match so far</h2></summary><Gaps matches={view.gap_analysis} /></details>
      </aside>
    </div>
  );
}
