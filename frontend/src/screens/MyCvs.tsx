import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Visitor } from "../App";
import { goTo } from "../hooks";
import { Ask } from "../parts/Ask";
import { Problem } from "../parts/Small";
import { Stage } from "../parts/Stage";
import type { Listed } from "../types";

const STAGES = { interview: "In the interview", review: "Waiting for your review", working: "Being written", stopped: "Stopped, ready to continue", done: "Ready" };

/** Only this visitor's CVs. The server checks that too. */
export function MyCvs({ visitor, onGone }: { visitor: Visitor; onGone: () => Promise<void> }) {
  const [cvs, setCvs] = useState<Listed[] | null>(null);
  const [problem, setProblem] = useState("");
  const [asking, setAsking] = useState<{ title: string; yes: string; work: () => Promise<void> } | null>(null);
  const load = () => api.list().then(setCvs).catch((e: ApiError) => (e.status === 401 ? setCvs([]) : setProblem(e.message)));
  useEffect(() => void load(), []);

  const remove = (cv: Listed) => setAsking({ title: `Delete ${cv.role ? `the CV for ${cv.role}` : "this CV"} and everything in it?`, yes: "Yes, delete it",
    work: () => api.remove(cv.id).then(load).catch((e: ApiError) => setProblem(e.message)) });
  const leave = () => setAsking({ title: visitor === "member" ? "Delete all your CVs and your account?" : "Delete everything you made here?", yes: "Yes, delete all",
    work: () => api.deleteAccount().then(onGone).then(() => goTo("/")).catch((e: ApiError) => setProblem(e.message)) });

  return (
    <>
    <Stage title="My CVs"><p>Each one is deleted 7 days after you start it.</p></Stage>
    <section className="sheet mine" aria-label="My CVs">
      <Problem text={problem} />
      {cvs?.length === 0 && <p>There is nothing here yet. <a href="#/">Start a CV</a></p>}
      <ul>
        {cvs?.map((cv) => (
          <li className="card" key={cv.id}>
            <a href={`#/cv/${cv.id}`}><b>{cv.role || "A CV"}</b></a>
            <small>{STAGES[cv.stage]}{cv.score !== null && `, ATS estimate ${cv.score}`}. Started {new Date(cv.created_at).toLocaleDateString()}.</small>
            <button className="plain danger" onClick={() => remove(cv)} aria-label={`Delete ${cv.role || "this CV"}`}>Delete</button>
          </li>
        ))}
      </ul>
      {visitor !== "nobody" && <button className="link danger" onClick={leave}>
        {visitor === "member" ? "Delete my account and everything in it" : "Delete everything I made here"}</button>}
      {asking && <Ask title={asking.title} yes={asking.yes} onYes={() => void asking.work()} onClose={() => setAsking(null)} />}
    </section>
    </>
  );
}
