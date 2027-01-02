import { useEffect, useMemo, useState } from "react";
import { api, ApiError, fileAddress } from "../api";
import type { Visitor } from "../App";
import { goTo, useActivity } from "../hooks";
import { Ask } from "../parts/Ask";
import { LetterTab } from "../parts/LetterTab";
import { Paper } from "../parts/Paper";
import { prove, ProofPanel } from "../parts/Proof";
import { ScoreTab } from "../parts/ScoreTab";
import { SideBySide } from "../parts/SideBySide";
import { Problem, Steps, Sweep } from "../parts/Small";
import { Stage } from "../parts/Stage";
import type { Activity, Template, View } from "../types";

type Tab = "cv" | "score" | "changes" | "letter" | "activity";

/** Screen 5: the CV with the proof of each line, its score, what changed, the cover letter and what every agent did. */
export function Results({ view, visitor, onView }: { view: View; visitor: Visitor; onView: (view: View) => void }) {
  const report = view.report!;
  const [tab, setTab] = useState<Tab>("cv");
  const [templates, setTemplates] = useState<Template[]>([]);
  const [template, setTemplate] = useState("simple");
  const [own, setOwn] = useState(false); // this page's own request for a letter is running
  const [problem, setProblem] = useState("");
  const [asking, setAsking] = useState(false);
  const [picked, setPicked] = useState(""); // the line whose proof is open
  const [seen, setSeen] = useState(false); // at least one line was clicked
  const writing = own || view.stage === "working"; // after a reload, the server may still be writing
  const activity = useActivity(view.id, writing);
  useEffect(() => void api.templates().then(setTemplates).catch(() => {}), []);

  const letter = async (work: () => Promise<View>) => {
    setOwn(true);
    setProblem("");
    try {
      onView(await work());
    } catch (error) {
      setProblem((error as ApiError).message);
      await api.view(view.id).then(onView).catch(() => {});
    }
    setOwn(false);
  };
  const over = !own && view.stage === "working" && (activity?.stage === "done" || activity?.stage === "stopped");
  useEffect(() => {
    if (over) void api.view(view.id).then(onView).catch(() => {});
  }, [over, view.id, onView]);

  const remove = () => api.remove(view.id).then(() => goTo("/")).catch((e: ApiError) => setProblem(e.message));

  const proven = useMemo(() => prove(view.document!, activity?.verdicts ?? [], view.facts), [view.document, view.facts, activity]);
  const lines = proven.flatMap((s) => s.entries.flatMap((e) => [e.heading, ...e.lines.flat()]));
  const proof = lines.find((piece) => piece.key === picked)?.proof ?? null;
  // The light: first on a line of the CV, if possible under a job, so the person finds the proof. After one click, on the PDF.
  const work = proven.filter((s) => s.title === "Experience").flatMap((s) => s.entries.flatMap((e) => e.lines.flat()));
  const next = seen || !activity ? undefined : [...work, ...lines].find((piece) => piece.proof);
  const pick = (key: string, line: HTMLElement) => {
    setSeen(true);
    setPicked(key === picked ? "" : key);
    // The panel opens beside the line on a computer, and over the lower half of a phone. Either way, both stay in view.
    const wide = window.matchMedia?.("(min-width: 1000px)").matches;
    requestAnimationFrame(() => (wide ? document.getElementById("proof") : line)?.scrollIntoView?.({ block: "nearest" }));
  };
  const close = () => {
    setPicked("");
    document.querySelector<HTMLElement>(".line[aria-expanded=true]")?.focus(); // the keyboard goes back to where it was
  };

  const tabs: [Tab, string][] = [["cv", "CV"], ["score", "Score"], ...(view.path === "B" ? [["changes", "Changes"] as [Tab, string]] : []),
    ["letter", "Cover letter"], ["activity", "Activity"]];
  const isLetter = tab === "letter" && !!view.letter?.paragraphs.length;
  const file = isLetter ? "letter" : "cv";

  return (
    <>
      <Stage step={5} above={view.role && <p className="count">{view.role}</p>} title="Your CV is ready">
        <p>Every line was checked against your own words. ATS estimate {report.score_after.total} of 100.</p>
        <div className="tabs" role="tablist">
          {tabs.map(([key, title]) => (
            <button key={key} role="tab" id={`tab-${key}`} aria-selected={tab === key} aria-controls="panel" onClick={() => setTab(key)}>{title}</button>
          ))}
        </div>
      </Stage>
      <div className="sheet results">
      {report.weak_match && <p className="hint">You show {report.must_matched} of the {report.must_total} must-haves.
        This is an honest CV, but this job may be a stretch.</p>}
      <div id="panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        {(tab === "cv" || isLetter) && templates.length > 0 && (
          <fieldset className="designs"><legend>Design</legend>
            {templates.map((t) => (
              <label key={t.id} className="path"><input type="radio" name="design" checked={template === t.id} onChange={() => setTemplate(t.id)} />
                <span><b>{t.title}</b><small>{t.about}</small></span></label>
            ))}
          </fieldset>
        )}
        {tab === "cv" && <div className="reading">
          <Paper cv={view.document!} proven={proven} template={template} picked={picked} next={next?.key ?? ""} onPick={pick} />
          <ProofPanel proof={proof} onClose={close} />
          {proof && <i className="tie" aria-hidden="true" />}
        </div>}
        {tab === "score" && <ScoreTab report={report} />}
        {tab === "changes" && <SideBySide report={report} />}
        {tab === "letter" && <LetterTab view={view} writing={writing} template={template}
          onWrite={() => letter(() => (view.stage === "stopped" ? api.carryOn(view.id) : api.makeLetter(view.id)))} />}
        {tab === "activity" && <ActivityTab view={view} activity={activity} />}
      </div>
      <Problem text={problem} />
      <div className="foot">
        {visitor === "guest" && <p className="note">You are a guest, so this CV opens only in this browser. <a href="#/account">Open a free account</a> to reach it from your phone too.</p>}
        <button className="link danger" onClick={() => setAsking(true)}>Delete this CV</button>
      </div>
      <div className="stay">
        <ShareButton address={fileAddress(view.id, `${file}.pdf`, template)} name={isLetter ? "My-cover-letter.pdf" : "My-CV.pdf"} />
        <a className="button second" href={fileAddress(view.id, `${file}.docx`, template)} download>{isLetter ? "Letter in Word" : "Word"}</a>
        <a className="button" href={fileAddress(view.id, `${file}.pdf`, template)} download>{isLetter ? "Letter as PDF" : "PDF"}{tab === "cv" && activity && !next && <Sweep />}</a>
      </div>
      </div>
      {asking && <Ask title="Delete this CV and everything in it?" yes="Yes, delete it" onYes={() => void remove()} onClose={() => setAsking(false)} />}
    </>
  );
}

/** Phones can send the PDF straight to WhatsApp or mail. Other devices do not show this button. */
function ShareButton({ address, name }: { address: string; name: string }) {
  const probe = { files: [new File(["x"], "x.pdf", { type: "application/pdf" })] };
  if (!navigator.canShare?.(probe)) return null;
  const share = async () => {
    const reply = await fetch(address);
    await navigator.share({ files: [new File([await reply.blob()], name, { type: "application/pdf" })] });
  };
  return <button className="plain" onClick={() => void share().catch(() => {})}>Share</button>;
}

function ActivityTab({ view, activity }: { view: View; activity: Activity | null }) {
  const verdicts = [...(activity?.verdicts ?? []), ...(activity?.letter_verdicts ?? [])];
  const removed = [...view.report!.removed, ...(view.letter?.removed ?? [])];
  return (
    <section className="card activity">
      <div><h2>What each agent did</h2>
      <Steps steps={activity?.steps ?? []} /></div>
      <div><h2>Every verdict</h2>
      <ul className="verdicts">
        {verdicts.map((v, n) => (
          <li key={n} className={v.supported ? "yes" : "no"}><b>{v.supported ? "Supported" : "Refused"}</b> {v.claim}
            <small>{v.by === "fact_checker" ? "Fact-Checker" : "Code check"}, try {v.attempt}, facts {v.fact_ids.join(", ") || "none"}: {v.reason}</small></li>
        ))}
      </ul>
      {removed.length > 0 && <><h3>Removed</h3><ul>{removed.map((line, n) => <li key={n}>{line}</li>)}</ul></>}</div>
      <div><h2>Where the facts came from</h2>
      <ul className="sources">
        {view.facts.filter((f) => f.confirmed).map((f) => <li key={f.id}><b>{f.id}</b> {f.text} <small>{f.where}</small></li>)}
      </ul></div>
    </section>
  );
}
