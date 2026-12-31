import { useState } from "react";
import type { Part, Report, Row } from "../types";

const TAGS = { same: "Same", changed: "Reworded", added: "New", removed: "Left out" };

/** Path B: the old CV on the left, the new one on the right, with every changed word marked. */
export function SideBySide({ report }: { report: Report }) {
  const [onlyChanges, setOnlyChanges] = useState(false);
  const rows = report.side_by_side.filter((r) => !onlyChanges || r.kind !== "same");
  const moved = report.changes.filter((c) => c.type === "Moved");
  let last = "";
  return (
    <section className="card compare">
      <h2>Before and after</h2>
      <p className="legend"><del>Taken out</del> <ins>Put in</ins> Everything else is the same.</p>
      <label className="check"><input type="checkbox" checked={onlyChanges} onChange={(e) => setOnlyChanges(e.target.checked)} /> Show only what changed</label>
      <div className="compare-head" aria-hidden="true"><b>Your old CV</b><b>Your new CV</b></div>
      {rows.map((row, n) => {
        const title = row.under ? `${row.section}: ${row.under}` : row.section;
        const heading = title !== last;
        last = title;
        return <div key={n}>{heading && <h3>{title}</h3>}<CompareRow row={row} /></div>;
      })}
      {moved.length > 0 && <><h3>Moved up</h3><ul>{moved.map((c, n) => <li key={n}>{c.old}. {c.why}</li>)}</ul></>}
    </section>
  );
}

function CompareRow({ row }: { row: Row }) {
  return (
    <div className={`compare-row ${row.kind}`}>
      <p className="old"><span className="hidden">Old: </span>{row.old.length ? <Words parts={row.old} /> : <i>Not in your old CV</i>}</p>
      <p className="new"><span className="hidden">New: </span>{row.new.length ? <Words parts={row.new} /> : <i>Not in the new CV</i>}</p>
      <small><span className="tag">{TAGS[row.kind]}</span> {[row.source && `Source: ${row.source}.`, row.why].filter(Boolean).join(" ")}</small>
    </div>
  );
}

function Words({ parts }: { parts: Part[] }) {
  return <>{parts.map((p, n) => (
    <span key={n}>{n > 0 && " "}{p.mark === "removed" ? <del>{p.text}</del> : p.mark === "added" ? <ins>{p.text}</ins> : p.text}</span>
  ))}</>;
}
