import { useEffect, useState } from "react";
import { api, ApiError, fileAddress } from "../api";
import type { Visitor } from "../App";
import { goTo, useActivity } from "../hooks";
import { LetterTab } from "../parts/LetterTab";
import { Paper } from "../parts/Paper";
import { ScoreTab } from "../parts/ScoreTab";
import { SideBySide } from "../parts/SideBySide";
import { Steps } from "../parts/Small";
import type { Activity, Template, View } from "../types";

type Tab = "cv" | "score" | "changes" | "letter" | "activity";

/** Screen 5: the CV, its score, what changed, the cover letter and what every agent did. */
export function Results({ view, visitor, onView }: { view: View; visitor: Visitor; onView: (view: View) => void }) {
  const report = view.report!;
  const [tab, setTab] = useState<Tab>("cv");
  const [templates, setTemplates] = useState<Template[]>([]);
  const [template, setTemplate] = useState("simple");
  const [own, setOwn] = useState(false); // this page's own request for a letter is running
  const [problem, setProblem] = useState("");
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

  const remove = async () => {
    if (!window.confirm("Delete this CV and everything in it? This cannot be undone.")) return;
    await api.remove(view.id).then(() => goTo("/")).catch((e: ApiError) => setProblem(e.message));
  };

  const tabs: [Tab, string][] = [["cv", "CV"], ["score", "Score"], ...(view.path === "B" ? [["changes", "Changes"] as [Tab, string]] : []),
    ["letter", "Cover letter"], ["activity", "Activity"]];
  const isLetter = tab === "letter" && !!view.letter?.paragraphs.length;
  const file = isLetter ? "letter" : "cv";

  return (
    <div className="results">
      <h1>Your CV is ready</h1>
      {report.weak_match && <p className="hint">You show {report.must_matched} of the {report.must_total} must-haves.
        This is an honest CV, but this job may be a stretch.</p>}
      {visitor === "guest" && <p className="note">You are a guest, so this CV opens only in this browser. <a href="#/account">Open a free account</a> to reach it from your phone too.</p>}
      <div className="tabs" role="tablist">
        {tabs.map(([key, title]) => (
          <button key={key} role="tab" id={`tab-${key}`} aria-selected={tab === key} aria-controls="panel" onClick={() => setTab(key)}>{title}</button>
        ))}
      </div>
      <div id="panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        {(tab === "cv" || isLetter) && templates.length > 0 && (
          <fieldset className="designs"><legend>Design</legend>
            {templates.map((t) => (
              <label key={t.id} className="path"><input type="radio" name="design" checked={template === t.id} onChange={() => setTemplate(t.id)} />
                <span><b>{t.title}</b><small>{t.about}</small></span></label>
            ))}
          </fieldset>
        )}
        {tab === "cv" && <Paper cv={view.document!} template={template} />}
        {tab === "score" && <ScoreTab report={report} />}
        {tab === "changes" && <SideBySide report={report} />}
        {tab === "letter" && <LetterTab view={view} writing={writing} problem={problem} template={template}
          onWrite={() => letter(() => (view.stage === "stopped" ? api.carryOn(view.id) : api.makeLetter(view.id)))} />}
        {tab === "activity" && <ActivityTab view={view} activity={activity} />}
      </div>
      <div className="actions stay">
        <button className="plain danger" onClick={remove}>Delete</button>
        <ShareButton address={fileAddress(view.id, `${file}.pdf`, template)} name={isLetter ? "My-cover-letter.pdf" : "My-CV.pdf"} />
        <a className="button second" href={fileAddress(view.id, `${file}.docx`, template)} download>{isLetter ? "Letter in Word" : "Word"}</a>
        <a className="button" href={fileAddress(view.id, `${file}.pdf`, template)} download>{isLetter ? "Letter as PDF" : "PDF"}</a>
      </div>
    </div>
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
    <section className="card activity"><h2>What each agent did</h2>
      <Steps steps={activity?.steps ?? []} />
      <h3>Every verdict</h3>
      <ul className="verdicts">
        {verdicts.map((v, n) => (
          <li key={n} className={v.supported ? "yes" : "no"}><b>{v.supported ? "Supported" : "Refused"}</b> {v.claim}
            <small>{v.by === "fact_checker" ? "Fact-Checker" : "Code check"}, try {v.attempt}, facts {v.fact_ids.join(", ") || "none"}: {v.reason}</small></li>
        ))}
      </ul>
      {removed.length > 0 && <><h3>Removed</h3><ul>{removed.map((line, n) => <li key={n}>{line}</li>)}</ul></>}
      <h3>Where the facts came from</h3>
      <ul className="sources">
        {view.facts.filter((f) => f.confirmed).map((f) => <li key={f.id}><b>{f.id}</b> {f.text} <small>{f.where}</small></li>)}
      </ul>
    </section>
  );
}
