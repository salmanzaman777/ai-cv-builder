import type { View } from "../types";
import { Live, Problem } from "./Small";

/** The cover letter. It is written only when the person asks for it. */
export function LetterTab({ view, writing, problem, template, onWrite }: {
  view: View; writing: boolean; problem: string; template: string; onWrite: () => void;
}) {
  if (writing) {
    return <section className="card narrow"><h2>Writing and checking your cover letter</h2>
      <p>It uses the same facts as your CV, and the same Fact-Checker reads every sentence.</p><Live>This can take up to a minute…</Live></section>;
  }
  if (view.letter?.paragraphs.length) {
    return <article className={`paper letter ${template}`} aria-label="Cover letter preview">
      {view.letter.paragraphs.map((p, n) => <p key={n}>{p}</p>)}</article>;
  }
  return (
    <section className="card narrow">
      <h2>A cover letter for this job</h2>
      <Problem text={problem} />
      {view.letter ? <p>I could not write a letter for this job from your facts alone, so there is none. You can try once more.</p>
        : <p>I use only the facts you confirmed. Every sentence about you is checked, the same way as your CV.</p>}
      <div className="actions"><button className="button" onClick={onWrite}>{view.stage === "stopped" ? "Continue" : "Write my cover letter"}</button></div>
    </section>
  );
}
