import type { CvDocument } from "../types";

/** A preview of the file. The Modern design prints the skills after the summary, like the PDF. */
export function Paper({ cv, template }: { cv: CvDocument; template: string }) {
  const sections = [...cv.sections].sort((a, b) => order(a.title, template) - order(b.title, template));
  return (
    <article className={`paper ${template}`} aria-label="CV preview">
      <h2 className="cv-name">{cv.name}</h2>
      <p className="cv-contact">{cv.contact.join("  |  ")}</p>
      {sections.map((s) => (
        <section key={s.title}><h3>{s.title}</h3>
          {s.entries.map((e, n) => (
            <div key={n}>
              {e.heading && <p className="cv-entry">{e.heading}{e.dates && <span>{e.dates}</span>}</p>}
              {s.title === "Experience" || s.title === "Projects"
                ? <ul>{e.lines.map((line, m) => <li key={m}>{line}</li>)}</ul>
                : e.lines.map((line, m) => <p key={m}>{line}</p>)}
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
