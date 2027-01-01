import type { Report } from "../types";

const PARTS = [["must_haves", "Must-haves"], ["nice_to_haves", "Nice-to-haves"], ["sections", "Sections"], ["length", "Length"], ["format", "Format"]];

/** The ATS estimate, before and after. */
export function ScoreTab({ report }: { report: Report }) {
  const { score_before: before, score_after: after } = report;
  return (
    <section className="card">
      <h2>ATS estimate</h2>
      <p className="score">{before && <><span className="was">{before.total}</span> <span aria-label="became">→</span> </>}<b>{after.total}</b> <small>of 100</small></p>
      <table>
        <thead><tr><th>Part</th>{before && <th>Before</th>}<th>Now</th><th>Out of</th></tr></thead>
        <tbody>{PARTS.map(([key, label]) => (
          <tr key={key}><td>{label}</td>{before && <td>{before.parts[key]}</td>}<td>{after.parts[key]}</td><td>{after.out_of[key]}</td></tr>
        ))}</tbody>
      </table>
      <h3>A scanner finds these words</h3>
      <p className="chips">{after.matched.length ? after.matched.map((k) => <span className="ok" key={k}>{k}</span>) : "None yet"}</p>
      <h3>A scanner does not find these words</h3>
      <p className="chips">{after.missing.length ? after.missing.map((k) => <span key={k}>{k}</span>) : "None"}</p>
      <p className="note">This is my own estimate from a fixed formula. It looks for words, as many scanners do, so a fact said in other words may not count. It is not any employer's real score.</p>
    </section>
  );
}
