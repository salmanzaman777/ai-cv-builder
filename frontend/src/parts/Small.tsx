import type { ReactNode } from "react";
import type { Match, Step } from "../types";

export function Problem({ text }: { text: string }) {
  return <div role="alert">{text && <p className="problem">{text}</p>}</div>;
}

/** The light on the next step. It is placed in one spot only. The ring around that spot comes from app.css. */
export const Sweep = () => <i className="sweep" aria-hidden="true" />;

export function Button({ busy = false, idle, working, ...rest }: {
  busy?: boolean; idle: ReactNode; working: string;
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className={busy ? "button working" : "button"} disabled={busy} {...rest}>{busy ? working : idle}</button>;
}

const MARKS = { matched: "✓", transferable: "~", missing: "–" };
const ORDER = Object.keys(MARKS);

/** What the job asks for, and how much of it the person has shown so far. */
export function Needs({ matches }: { matches: Match[] }) {
  const shown = matches.filter((m) => m.status === "matched").length;
  const bar = [...matches].sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status));
  return (
    <section className="needs">
      <h2>You show {shown} of {matches.length} needs</h2>
      <p className="bar" aria-hidden="true">{bar.map((m) => <i key={m.id + m.status} className={m.status} />)}</p>
      <ul>
        {matches.map((m) => (
          <li key={m.id} className={m.status}>
            <span aria-hidden="true">{MARKS[m.status]}</span>
            <div>
              <b>{m.need}</b> {!m.must_have && <span className="tag">nice to have</span>}
              <small>{m.reason === "Not asked yet." ? "Not asked yet" : `${m.status[0].toUpperCase()}${m.status.slice(1)}${m.reason && `. ${m.reason}`}`}</small>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** What each agent and each code step did. */
export function Steps({ steps, newestFirst = false }: { steps: Step[]; newestFirst?: boolean }) {
  const rows = steps.map((s, n) => (
    <li key={n} className={s.agent ? "agent" : "code"}>
      <b>{s.who}</b> <span>{s.said}</span> <small>{s.agent ? `${(s.seconds ?? 0).toFixed(1)} s` : "code"}</small>
    </li>
  ));
  return <ol className="steps-done" aria-label="Finished steps">{newestFirst ? rows.reverse() : rows}</ol>;
}

export function Live({ children }: { children: ReactNode }) {
  return <p className="live" role="status">{children}</p>;
}
