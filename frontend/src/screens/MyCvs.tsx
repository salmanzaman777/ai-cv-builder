import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Visitor } from "../App";
import { goTo } from "../hooks";
import { Problem } from "../parts/Small";
import type { Listed } from "../types";

const STAGES = { interview: "In the interview", review: "Waiting for your review", working: "Being written", stopped: "Stopped, ready to continue", done: "Ready" };

/** Only this visitor's CVs. The server checks that too. */
export function MyCvs({ visitor, onGone }: { visitor: Visitor; onGone: () => Promise<void> }) {
  const [cvs, setCvs] = useState<Listed[] | null>(null);
  const [problem, setProblem] = useState("");
  const load = () => api.list().then(setCvs).catch((e: ApiError) => (e.status === 401 ? setCvs([]) : setProblem(e.message)));
  useEffect(() => void load(), []);

  const remove = async (id: string) => {
    if (!window.confirm("Delete this CV and everything in it? This cannot be undone.")) return;
    await api.remove(id).then(load).catch((e: ApiError) => setProblem(e.message));
  };
  const leave = async () => {
    if (!window.confirm("Delete all your CVs and your account? This cannot be undone.")) return;
    await api.deleteAccount().then(onGone).then(() => goTo("/")).catch((e: ApiError) => setProblem(e.message));
  };

  return (
    <section className="mine">
      <h1>My CVs</h1>
      <p className="lead">Each one is deleted 7 days after you start it.</p>
      <Problem text={problem} />
      {cvs?.length === 0 && <p>There is nothing here yet. <a href="#/">Start a CV</a></p>}
      <ul>
        {cvs?.map((cv) => (
          <li className="card" key={cv.id}>
            <a href={`#/cv/${cv.id}`}><b>{cv.role || "A CV"}</b></a>
            <small>{STAGES[cv.stage]}{cv.score !== null && `, ATS estimate ${cv.score}`}. Started {new Date(cv.created_at).toLocaleDateString()}.</small>
            <button className="plain danger" onClick={() => void remove(cv.id)} aria-label={`Delete ${cv.role || "this CV"}`}>Delete</button>
          </li>
        ))}
      </ul>
      {visitor !== "nobody" && <button className="link danger" onClick={() => void leave()}>
        {visitor === "member" ? "Delete my account and everything in it" : "Delete everything I made here"}</button>}
    </section>
  );
}
