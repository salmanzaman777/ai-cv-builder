import { Needs, Sweep } from "../parts/Small";
import { Stage } from "../parts/Stage";
import type { View } from "../types";

/** Path B, screen 3: how the old CV fits this job, before the first question. */
export function GapAnalysis({ view, onNext }: { view: View; onNext: () => void }) {
  return (
    <>
      <Stage step={1} above={<p className="count">{view.role || "Your CV"}</p>} title="How your CV matches this job">
        <p>I ask only about must-haves that you may have but did not mention. If you do not have one, say so. I never fill a gap myself.</p>
        <button className="button" onClick={onNext}>Answer {view.open_topics} question{view.open_topics === 1 ? "" : "s"}<Sweep /></button>
      </Stage>
      <div className="sheet"><Needs matches={view.gap_analysis} /></div>
    </>
  );
}
