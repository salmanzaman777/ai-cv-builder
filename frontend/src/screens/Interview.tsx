import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api } from "../api";
import { useWork } from "../hooks";
import { Button, Needs, Problem, Sweep } from "../parts/Small";
import { Stage } from "../parts/Stage";
import type { View } from "../types";

const DONT_HAVE = "I don't have this.";

/** Screen 2: one question at a time. The list of needs fills up beside it. */
export function Interview({ view, onView }: { view: View; onView: (view: View) => void }) {
  const question = view.question!;
  const [answer, setAnswer] = useState("");
  const { busy, problem, run } = useWork();
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    window.scrollTo(0, 0); // every question stands at the top
    box.current?.focus({ preventScroll: true });
  }, [question.number]);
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

  const count = <p className="count">Question {question.number} of up to {question.of_up_to}{view.role && ` for ${view.role}`}</p>;
  return (
    <>
      <Stage step={1} above={count} title={question.text}>
        {question.note && <p className="heard">{question.note}</p>}
        {question.why && <p>Why I ask: {question.why}</p>}
      </Stage>
      <div className="sheet two">
        <section aria-label="Interview">
          <Problem text={problem} />
          <form className="answer" onSubmit={submit}>
            <label className="hidden" htmlFor="answer">Your answer</label>
            <textarea id="answer" ref={box} rows={3} maxLength={2000} placeholder="Type your answer" value={answer}
              onChange={(e) => setAnswer(e.target.value)} onKeyDown={keys} readOnly={busy} />
            <div className="row">
              <button type="button" className="plain" disabled={busy} onClick={() => send(DONT_HAVE)}>I don't have this</button>
              <button type="button" className="plain" disabled={busy} onClick={() => send("", true)}>That is enough</button>
              <Button busy={busy} idle={<>Send{answer.trim() && <Sweep />}</>} working="Reading…" />
            </div>
            {!answer.trim() && !busy && <Sweep key={question.number} />}
          </form>
          {view.chat.length > 0 && (
            <ol className="older" aria-label="Your answers so far">
              {[...view.chat].reverse().map((c, n) => (
                <li key={view.chat.length - n}>
                  <span>{c.question}</span>
                  <p>{c.answer}</p>
                  {c.saved.length > 0 && <b>Saved {c.saved.length} fact{c.saved.length === 1 ? "" : "s"}</b>}
                </li>
              ))}
            </ol>
          )}
        </section>
        <aside><Needs matches={view.gap_analysis} /></aside>
      </div>
    </>
  );
}
