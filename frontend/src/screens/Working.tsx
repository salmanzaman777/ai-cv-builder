import { useEffect } from "react";
import { useActivity } from "../hooks";
import { Live, Problem, Steps } from "../parts/Small";

/** The waiting screen. `mine` is true while this page's own request is running. */
export function Working({ id, mine, problem, onDone, onContinue }: {
  id: string; mine: boolean; problem: string; onDone: () => void; onContinue: () => void;
}) {
  const activity = useActivity(id, true);
  const stage = activity?.stage;
  useEffect(() => {
    if (!mine && (stage === "done" || stage === "interview" || stage === "review")) onDone();
  }, [mine, stage, onDone]);

  return (
    <section className="card narrow waiting">
      <h1>Writing and checking your CV</h1>
      <p className="lead">This can take up to 90 seconds. You can lock your phone. The work goes on.</p>
      <Problem text={problem} />
      <Steps steps={activity?.steps ?? []} />
      {!mine && stage === "stopped" ? (
        <>
          <p className="hint">The work stopped. Everything so far is saved.</p>
          <button className="button" onClick={onContinue}>Continue</button>
        </>
      ) : <Live>Working on the next step…</Live>}
    </section>
  );
}
