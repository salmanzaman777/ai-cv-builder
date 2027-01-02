import type { CSSProperties } from "react";
import type { Report } from "../types";

const PARTS = [["must_haves", "Must-haves"], ["nice_to_haves", "Nice-to-haves"], ["sections", "Sections"], ["length", "Length"], ["format", "Format"]];

/** The ATS estimate, before and after: one number, and a bar for each part that counts for this job. */
export function ScoreTab({ report }: { report: Report }) {
  const { score_before: before, score_after: after } = report;
  return (
    <section className="card scores">
      <div>
        <h2>ATS estimate</h2>
        <p className="score"><b>{after.total}</b> of 100</p>
        {before && <p className="note">Your old CV had <span>{before.total}</span>.</p>}
      </div>
      <ul className="meters">
        {PARTS.filter(([key]) => after.out_of[key] > 0).map(([key, label]) => (
          <li key={key}>
            <b>{label}</b> <span>{after.parts[key]} of {after.out_of[key]}{before && <small>, was {before.parts[key]}</small>}</span>
            <meter aria-label={label} max={after.out_of[key]} value={after.parts[key]} style={{ "--share": `${(100 * after.parts[key]) / after.out_of[key]}%` } as CSSProperties} />
          </li>
        ))}
      </ul>
      <div><h3>A scanner finds these words</h3>
        <p className="chips">{after.matched.length ? after.matched.map((k) => <span className="ok" key={k}>{k}</span>) : "None yet"}</p></div>
      <div><h3>A scanner does not find these words</h3>
        <p className="chips">{after.missing.length ? after.missing.map((k) => <span key={k}>{k}</span>) : "None"}</p></div>
      <p className="note">This is my own estimate from a fixed formula. It looks for words, as many scanners do, so a fact said in other words may not count. It is not any employer's real score.</p>
    </section>
  );
}
