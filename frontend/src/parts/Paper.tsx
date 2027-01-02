import { Fragment } from "react";
import type { CvDocument } from "../types";
import type { Piece, ProvenSection } from "./Proof";
import { Sweep } from "./Small";

/** A preview of the file. Each piece with a proof can be clicked. The Modern design prints the skills after the summary, like the PDF. */
export function Paper({ cv, proven, template, picked, next, onPick }: {
  cv: CvDocument; proven: ProvenSection[]; template: string; picked: string; next: string; onPick: (key: string, line: HTMLElement) => void;
}) {
  const sections = [...proven].sort((a, b) => order(a.title, template) - order(b.title, template));
  // A real button cannot break over two lines like text does, so this is a span that works like a button, also with the keyboard.
  const show = ({ key, text, proof }: Piece) => (proof ? (
    <span role="button" tabIndex={0} className="line" aria-expanded={key === picked} aria-controls="proof" onClick={(e) => onPick(key, e.currentTarget)}
      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onPick(key, e.currentTarget); } }}>{text}{key === next && <Sweep />}</span>
  ) : text);
  const joined = (pieces: Piece[], joiner: string) => pieces.map((piece, n) => <Fragment key={piece.key}>{n > 0 && joiner}{show(piece)}</Fragment>);
  return (
    <article className={`paper ${template}`} aria-label="CV preview">
      <h2 className="cv-name">{cv.name}</h2>
      <p className="cv-contact">{cv.contact.join("  |  ")}</p>
      {sections.map((s) => (
        <section key={s.title}><h3>{s.title}</h3>
          {s.entries.map((e) => (
            <div key={e.heading.key}>
              {e.heading.text && <p className="cv-entry">{show(e.heading)}{e.dates && <span>{e.dates}</span>}</p>}
              {s.title === "Experience" || s.title === "Projects"
                ? <ul>{e.lines.map((line) => <li key={line[0].key}>{joined(line, s.joiner)}</li>)}</ul>
                : e.lines.map((line) => <p key={line[0].key}>{joined(line, s.joiner)}</p>)}
            </div>
          ))}
        </section>
      ))}
    </article>
  );
}

function order(title: string, template: string): number {
  if (template !== "modern") return 0;
  return title === "Summary" ? 0 : title === "Skills" ? 1 : 2;
}
