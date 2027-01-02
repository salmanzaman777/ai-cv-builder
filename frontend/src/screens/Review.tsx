import { useState, type FormEvent } from "react";
import { Needs, Problem } from "../parts/Small";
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

/** Screen 4: nothing is written until the person has confirmed their facts. */
export function Review({ view, problem, onSend }: { view: View; problem: string; onSend: (review: ReviewData) => void }) {
  const [contact, setContact] = useState<Contact>({ name: "", email: "", phone: "", place: "", link: "", ...view.contact });
  const [facts, setFacts] = useState<Fact[]>(view.facts);
  const [added, setAdded] = useState("");
  const change = (id: string, part: Partial<Fact>) => setFacts((all) => all.map((f) => (f.id === id ? { ...f, ...part } : f)));

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const before = new Map(view.facts.map((f) => [f.id, f]));
    const changes = facts.map((f): FactChange => {
      const old = before.get(f.id)!;
      const fixed = JSON.stringify(f.fixed) !== JSON.stringify(old.fixed);
      return { id: f.id, confirmed: f.confirmed, ...(f.text !== old.text && { text: f.text }), ...(fixed && { fixed: f.fixed }) };
    });
    onSend({ contact, facts: changes, added: added.split("\n").map((line) => line.trim()).filter(Boolean).slice(0, 20) });
  };

  const must = view.gap_analysis.filter((m) => m.must_have);
  return (
    <form className="review" onSubmit={submit}>
      <h1>Is this right?</h1>
      <p className="lead">Your CV will use only the facts you keep here. Fix anything, or untick it.</p>
      <Problem text={problem} />
      {view.weak_match && <p className="hint">You show {must.filter((m) => m.status === "matched").length} of the {must.length} must-haves.
        I can make you an honest CV, but this job may be a stretch.</p>}
      {view.path === "B" && <details className="card"><summary><h2>Gap analysis</h2></summary><Needs matches={view.gap_analysis} /></details>}
      <section className="card"><h2>Top of the CV</h2><p className="note">The AI never sees these.</p>
        <div className="grid">
          {CONTACT.map(([key, label, type]) => (
            <label className="field" key={key}>{label}
              <input type={type} value={contact[key]} required={key === "name"} minLength={key === "name" ? 2 : undefined}
                maxLength={key === "name" || key === "place" ? 80 : key === "phone" ? 40 : 120}
                onChange={(e) => setContact({ ...contact, [key]: e.target.value })} /></label>
          ))}
        </div></section>
      <div className="facts">
        {TITLES.map(([kind, title]) => {
          const group = facts.filter((f) => f.kind === kind);
          return group.length > 0 && (
            <section className="card" key={kind}><h2>{title}</h2>
              {kind === "personal" && <p className="note">These do not belong in a CV, so they are left out unless you tick them.</p>}
              {group.map((f) => <FactRow key={f.id} fact={f} title={title} all={facts} onChange={(part) => change(f.id, part)} />)}
            </section>
          );
        })}
      </div>
      <section className="card"><h2>Anything missing?</h2>
        <label className="field">One fact on each line
          <textarea rows={3} maxLength={4000} placeholder="I speak Urdu and English" value={added} onChange={(e) => setAdded(e.target.value)} /></label></section>
      <p className="note">I can show where each line came from. I cannot check it with an employer, so please keep only what is true.</p>
      <div className="actions stay"><button className="button">Generate my CV</button></div>
    </form>
  );
}

function FactRow({ fact, title, all, onChange }: { fact: Fact; title: string; all: Fact[]; onChange: (part: Partial<Fact>) => void }) {
  const fields = Object.keys(fact.fixed).length ? FIXED[fact.kind] : undefined;
  const other = all.find((f) => f.id === fact.contradicts);
  return (
    <div className={`fact${other ? " clash" : ""}`}>
      <input type="checkbox" checked={fact.confirmed} aria-label={`Keep: ${fact.text}`} onChange={(e) => onChange({ confirmed: e.target.checked })} />
      <div>
        {other && <p className="hint">This disagrees with “{other.text}”. Untick the wrong one.</p>}
        {fields ? (
          <div className="grid small">
            {fields.map(([key, label]) => (
              <label className="field" key={key}>{label}
                <input value={fact.fixed[key] ?? ""} maxLength={200} onChange={(e) => onChange({ fixed: { ...fact.fixed, [key]: e.target.value } })} /></label>
            ))}
          </div>
        ) : (
          <textarea rows={Math.max(1, Math.ceil(fact.text.length / 45))} maxLength={1000} aria-label={title} value={fact.text}
            onChange={(e) => onChange({ text: e.target.value })} />
        )}
        <small>From: {fact.where}</small>
      </div>
    </div>
  );
}
