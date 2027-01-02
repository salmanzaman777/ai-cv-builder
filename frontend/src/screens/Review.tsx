import { useState, type FormEvent, type KeyboardEvent } from "react";
import { Needs, Problem, Sweep } from "../parts/Small";
import { Stage } from "../parts/Stage";
import type { Contact, Fact, FactChange, Kind, Review as ReviewData, View } from "../types";

const TITLES: [Kind, string][] = [
  ["job", "Jobs"], ["duty", "What you did"], ["project", "Projects"], ["education", "Education"], ["certificate", "Certificates"],
  ["skill", "Skills"], ["language", "Languages"], ["other", "Other"], ["personal", "Personal"]];
const FIXED: Partial<Record<Kind, [string, string][]>> = {
  job: [["title", "Title"], ["employer", "Employer"], ["start", "From"], ["end", "To"]],
  education: [["name", "Name"], ["place", "Place"], ["date", "Date"]],
  certificate: [["name", "Name"], ["place", "Place"], ["date", "Date"]]};
const CONTACT: [keyof Contact, string, string][] = [
  ["name", "Name", "text"], ["email", "Email", "email"], ["phone", "Phone", "tel"], ["place", "City", "text"], ["link", "Link", "text"]];

/** The same rule as on the server: an empty fact is left out, even when it is ticked. */
const isKept = (f: Fact) => f.confirmed && (hasFields(f) ? Object.values(f.fixed) : [f.text]).some((value) => value.trim() !== "");
const hasFields = (f: Fact) => f.kind in FIXED && Object.keys(f.fixed).length > 0;
const count = (n: number) => `${n} fact${n === 1 ? "" : "s"}`;

/** Screen 4: nothing is written until the person has confirmed their facts. */
export function Review({ view, problem, onSend }: { view: View; problem: string; onSend: (review: ReviewData) => void }) {
  const [contact, setContact] = useState<Contact>({ name: "", email: "", phone: "", place: "", link: "", ...view.contact });
  const [facts, setFacts] = useState<Fact[]>(view.facts);
  const [added, setAdded] = useState("");
  const change = (id: string, part: Partial<Fact>) => setFacts((all) => all.map((f) => (f.id === id ? { ...f, ...part } : f)));
  const lines = added.split("\n").map((line) => line.trim()).filter(Boolean).slice(0, 20);
  const kept = facts.filter(isKept).length;

  // Facts that disagree stand together at the top. They stay there, so nothing jumps when one is unticked.
  const pairs = view.facts.flatMap((f) => {
    const other = view.facts.find((o) => o.id === f.contradicts);
    return other?.confirmed && f.confirmed ? [[other.id, f.id]] : [];
  });
  const now = new Map(facts.map((f) => [f.id, f]));
  const undecided = pairs.some((pair) => pair.every((id) => isKept(now.get(id)!)));
  const row = (f: Fact) => <FactRow key={f.id} fact={f} onChange={(part) => change(f.id, part)} />;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const before = new Map(view.facts.map((f) => [f.id, f]));
    const changes = facts.map((f): FactChange => {
      const old = before.get(f.id)!;
      const fixed = JSON.stringify(f.fixed) !== JSON.stringify(old.fixed);
      return { id: f.id, confirmed: f.confirmed, ...(f.text !== old.text && { text: f.text }), ...(fixed && { fixed: f.fixed }) };
    });
    onSend({ contact, facts: changes, added: lines });
  };

  // Browsers send a form when Enter is pressed in a small box. Here that would start the writing by accident.
  const keys = (event: KeyboardEvent) => { if (event.key === "Enter" && event.target instanceof HTMLInputElement) event.preventDefault(); };

  const must = view.gap_analysis.filter((m) => m.must_have);
  return (
    <>
      <Stage step={2} title="Is this right?"><p>Your CV will use only the facts you keep here. Fix anything, or untick it.</p></Stage>
      <form className="sheet two" onSubmit={submit} onKeyDown={keys}>
        <div className="facts">
          <Problem text={problem} />
          {view.weak_match && <p className="hint">You show {must.filter((m) => m.status === "matched").length} of the {must.length} must-haves.
            I can make you an honest CV, but this job may be a stretch.</p>}
          {pairs.length > 0 && (
            <section className="clash" aria-label="Which one is right?"><h2>Which one is right?</h2>
              <p className={undecided ? "hint" : "hint solved"}>{undecided ? `These facts disagree. Untick the wrong one${pairs.length > 1 ? "s" : ""}.` : "Solved. Your CV will use only what is ticked."}</p>
              {[...new Set(pairs.flat())].map((id) => row(now.get(id)!))}
              {undecided && <Sweep />}
            </section>
          )}
          <div className="card">
            {TITLES.map(([kind, title]) => {
              const group = facts.filter((f) => f.kind === kind && !pairs.flat().includes(f.id));
              return group.length > 0 && (
                <section key={kind}><h2>{title}</h2>
                  {kind === "personal" && <p className="note">These do not belong in a CV, so they are left out unless you tick them.</p>}
                  {group.map(row)}
                </section>
              );
            })}
            <section><h2>Anything missing?</h2>
              <label className="field">One fact on each line
                <textarea rows={3} maxLength={4000} placeholder="I speak Urdu and English" value={added} onChange={(e) => setAdded(e.target.value)} /></label>
              <p className="note">I can show where each line came from. I cannot check it with an employer, so please keep only what is true.</p></section>
          </div>
        </div>
        <aside><h2>Top of the CV</h2><p className="note">The AI never sees these.</p>
          {CONTACT.map(([key, label, type]) => (
            <label className="field" key={key}>{label}
              <input type={type} value={contact[key]} required={key === "name"} minLength={key === "name" ? 2 : undefined}
                maxLength={key === "name" || key === "place" ? 80 : key === "phone" ? 40 : 120}
                onChange={(e) => setContact({ ...contact, [key]: e.target.value })} /></label>
          ))}
          {view.path === "B" && <details className="quiet"><summary>Gap analysis</summary><Needs matches={view.gap_analysis} /></details>}
        </aside>
        <div className="stay">
          <p role="status">{count(kept + lines.length)} kept, {facts.length - kept} left out</p>
          <button className="button">Generate my CV{!undecided && <Sweep />}</button>
        </div>
      </form>
    </>
  );
}

function FactRow({ fact, onChange }: { fact: Fact; onChange: (part: Partial<Fact>) => void }) {
  const title = TITLES.find(([kind]) => kind === fact.kind)![1];
  return (
    <div className="fact">
      <input type="checkbox" checked={fact.confirmed} aria-label={`Keep: ${fact.text}`} onChange={(e) => onChange({ confirmed: e.target.checked })} />
      {hasFields(fact) ? (
        <div className="parts">
          {FIXED[fact.kind]!.map(([key, label]) => (
            <label className="field" key={key}>{label}
              {/* a textarea, because its box grows with a long title. It still holds one line only. */}
              <textarea rows={1} maxLength={200} value={fact.fixed[key] ?? ""}
                onChange={(e) => onChange({ fixed: { ...fact.fixed, [key]: e.target.value.replace(/\n/g, " ") } })} /></label>
          ))}
        </div>
      ) : (
        <textarea rows={Math.ceil(fact.text.length / 45) || 1} maxLength={1000} aria-label={title} value={fact.text}
          onChange={(e) => onChange({ text: e.target.value })} />
      )}
      <small>From: {fact.where}</small>
    </div>
  );
}
