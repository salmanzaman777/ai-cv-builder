import type { ReactNode } from "react";
import type { Match, Step } from "../types";

export function Problem({ text }: { text: string }) {
  return <div role="alert">{text && <p className="problem">{text}</p>}</div>;
}

export function Button({ busy = false, idle, working, ...rest }: {
  busy?: boolean; idle: ReactNode; working: string;
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className="button" disabled={busy} {...rest}>{busy ? working : idle}</button>;
}

const MARKS = { matched: "✓", transferable: "~", missing: "?" };

/** What the job asks for, next to what the person has shown so far. */
export function Gaps({ matches }: { matches: Match[] }) {
  return (
    <ul className="gaps">
      {matches.map((m) => (
        <li key={m.id} className={m.status}>
          <span className="dot" aria-hidden="true">{MARKS[m.status]}</span>
          <div>
            <b>{m.need}</b> <span className="tag">{m.must_have ? "must" : "nice"}</span>
            <small>{m.reason === "Not asked yet." ? "Not asked yet" : `${m.status[0].toUpperCase()}${m.status.slice(1)}${m.reason && `. ${m.reason}`}`}</small>
          </div>
        </li>
      ))}
    </ul>
  );
}

/** What each agent and each code step did. */
export function Steps({ steps }: { steps: Step[] }) {
  return (
    <ol className="steps-done">
      {steps.map((s, n) => (
        <li key={n} className={s.agent ? "agent" : "code"}>
          <b>{s.who}</b> <span>{s.said}</span> <small>{s.agent ? `${(s.seconds ?? 0).toFixed(1)} s` : "code"}</small>
        </li>
      ))}
    </ol>
  );
}

export function Live({ children }: { children: ReactNode }) {
  return <p className="live" role="status"><span className="pulse" aria-hidden="true" />{children}</p>;
}
