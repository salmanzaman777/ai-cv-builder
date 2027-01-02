import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Visitor } from "../App";
import { goTo } from "../hooks";
import { Live } from "../parts/Small";
import { Stage } from "../parts/Stage";
import type { Review as ReviewData, View } from "../types";
import { GapAnalysis } from "./GapAnalysis";
import { Interview } from "./Interview";
import { Results } from "./Results";
import { Review } from "./Review";
import { Working } from "./Working";

/** One CV from the first question to the files. The server's `stage` decides what is shown. */
export function Session({ id, visitor }: { id: string; visitor: Visitor }) {
  const [view, setView] = useState<View | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [seenGaps, setSeenGaps] = useState(false);
  const [sent, setSent] = useState<ReviewData | null>(null); // the facts that were just confirmed
  const [problem, setProblem] = useState("");

  const load = useCallback(() => {
    api.view(id).then((v) => { setView(v); setError(null); }).catch((e: ApiError) => setError(e));
  }, [id]);
  useEffect(load, [load]);
  // Every new screen opens at its top. The interview does this by itself for each question.
  const screen = sent ? "working" : view?.report ? "results" : view?.stage;
  useEffect(() => { if (screen && screen !== "interview") window.scrollTo(0, 0); }, [screen]);

  // On the facts page, a lost connection takes nothing away: the reason stands there, and the person can send again.
  const canStay = view?.stage === "review" && error?.status === 0;
  if (error && !canStay) return <Gone error={error} onRetry={load} />;
  if (!view) return <section className="stage"><Live>Opening your CV…</Live></section>;

  // The writing runs on the server. This page only starts it and then watches.
  const start = (work: () => Promise<View>) => {
    setProblem("");
    setError(null);
    work().then((v) => { setView(v); setSent(null); }).catch((e: ApiError) => {
      setSent(null);
      setProblem(e.message);
      if (e.status !== 422) load();
    });
  };
  const generate = (review: ReviewData) => {
    setSent(review);
    start(() => api.makeCv(id, review));
  };

  if (sent || view.stage === "review") return (
    <>
      {sent && <Working id={id} mine problem="" onDone={load} onContinue={() => {}} />}
      {/* stays alive while the server works: if the server refuses the facts, nothing that was typed is lost */}
      <div hidden={!!sent}><Review view={view} problem={problem} onSend={generate} /></div>
    </>
  );
  if (view.report && view.document) return <Results view={view} visitor={visitor} onView={setView} />;
  if (view.stage === "interview" && view.path === "B" && !view.chat.length && !seenGaps) {
    return <GapAnalysis view={view} onNext={() => setSeenGaps(true)} />;
  }
  if (view.stage === "interview" && view.question) return <Interview view={view} onView={setView} />;
  return <Working id={id} mine={false} problem={problem} onDone={load} onContinue={() => start(() => api.carryOn(id))} />;
}

function Gone({ error, onRetry }: { error: ApiError; onRetry: () => void }) {
  const login = error.status === 401;
  return (
    <div className="night"><Stage title={login ? "Please log in" : error.status === 404 ? "Nothing here" : "One moment"}>
      <p>{error.message}</p>
      <button className="button" onClick={() => (login ? goTo("/account") : error.status === 404 ? goTo("/") : onRetry())}>
        {login ? "Log in" : error.status === 404 ? "Start a new CV" : "Try again"}
      </button>
    </Stage></div>
  );
}
