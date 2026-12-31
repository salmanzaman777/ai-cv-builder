import { Gaps } from "../parts/Small";
import type { View } from "../types";

/** Path B, screen 3: how the old CV fits this job, before the first question. */
export function GapAnalysis({ view, onNext }: { view: View; onNext: () => void }) {
  const matched = view.gap_analysis.filter((m) => m.status === "matched").length;
  return (
    <section className="card narrow">
      <p className="crumb">{view.role || "Your CV"}</p>
      <h1>How your CV matches this job</h1>
      <p className="lead">You show {matched} of {view.gap_analysis.length} things this employer asks for.</p>
      <Gaps matches={view.gap_analysis} />
      <p className="note">I ask only about must-haves that you may have but did not mention. If you do not have one, say so. I never fill a gap myself.</p>
      <div className="actions">
        <button className="button" onClick={onNext}>Answer {view.open_topics} question{view.open_topics === 1 ? "" : "s"}</button>
      </div>
    </section>
  );
}
