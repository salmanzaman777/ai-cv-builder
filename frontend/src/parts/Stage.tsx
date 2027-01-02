import type { ReactNode } from "react";

const STEPS = ["Job ad", "Interview", "Your facts", "Writing and checking", "Your CV"];

/** The black top of a screen: where the person is, and one thing to read. `step` 5 means that all five are done. Small pages have no steps. */
export function Stage({ step, above, title, children }: { step?: number; above?: ReactNode; title: string; children?: ReactNode }) {
  return (
    <section className="stage">
      {step !== undefined && <ol className="way" aria-label="Your way to the CV">
        {STEPS.map((name, n) => <li key={name} className={n < step ? "past" : ""} aria-current={n === step ? "step" : undefined}>{name}</li>)}
      </ol>}
      <div aria-live="polite">{/* stays in place, so a new question is read aloud */}
        <div className="words" key={title}>{above}<h1>{title}</h1>{children}</div>
      </div>
    </section>
  );
}
