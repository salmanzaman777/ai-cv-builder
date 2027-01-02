import { useEffect } from "react";
import { useActivity } from "../hooks";
import { Live, Problem, Steps, Sweep } from "../parts/Small";
import { Stage } from "../parts/Stage";

/** The waiting screen: what is done, and the verdict of every line. `mine` is true while this page's own request is running. */
export function Working({ id, mine, problem, onDone, onContinue }: {
  id: string; mine: boolean; problem: string; onDone: () => void; onContinue: () => void;
}) {
  const activity = useActivity(id, true);
  const stage = activity?.stage;
  useEffect(() => {
    if (!mine && (stage === "done" || stage === "interview" || stage === "review")) onDone();
  }, [mine, stage, onDone]);

  const stopped = !mine && stage === "stopped";
  const steps = activity?.steps ?? [];
  const interviewEnds = steps.map((s) => s.who.startsWith("Interview")).lastIndexOf(true) + 1;
  // A line can be checked more than once. A Map keeps one entry for each line, with its latest verdict.
  const lines = [...new Map((activity?.verdicts ?? []).map((v) => [v.claim, v])).values()].reverse();
  const passed = lines.filter((v) => v.supported).length;

  return (
    <div className="night">
      <Stage step={3} title="Writing and checking your CV">
        {!stopped && <p>This can take up to 90 seconds. You can lock your phone. The work goes on.</p>}
      </Stage>
      <div className="sheet two">
        <section aria-label="Progress">
          <Problem text={problem} />
          {stopped ? (
            <>
              <p className="hint">The work stopped. Everything so far is saved.</p>
              <button className="button" onClick={onContinue}>Continue<Sweep /></button>
            </>
          ) : <Live>Working on the next step…</Live>}
          <Steps steps={steps.slice(interviewEnds)} newestFirst />
        </section>
        <section aria-label="Lines">
          <h2>{lines.length ? `${passed} line${passed === 1 ? "" : "s"} passed, ${lines.length - passed} refused` : "Every line is checked before it goes into your CV"}</h2>
          <ul className="checked" aria-label="Lines checked">
            {lines.map((v) => (
              <li key={v.claim} className={v.supported ? "yes" : "no"}>
                {v.supported ? <span>{v.claim}</span> : <><del>{v.claim}</del><small>{v.reason}</small></>}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
