import type { CvDocument, Fact, Verdict } from "../types";

/** What stands behind a piece of the CV: the person's words, and who checked the piece. */
export interface Proof { words: [string, string][]; by: Verdict["by"] | "facts" }
/** A piece of the CV that can be clicked when it has a proof. */
export interface Piece { key: string; text: string; proof: Proof | null }
export interface ProvenEntry { heading: Piece; dates: string; lines: Piece[][] }
export interface ProvenSection { title: string; joiner: string; entries: ProvenEntry[] }

const JOINERS: Record<string, string> = { Summary: " ", Skills: ", ", Languages: ", " }; // these print several pieces as one line
const KINDS: Record<string, string> = { Experience: "job", Education: "education", Certificates: "certificate", Languages: "language", "Personal details": "personal" };
const bare = (text: string) => text.replace(/\.+$/, ""); // a skill is printed without its last dot

/** Find the proof of every piece. It never guesses: a piece whose proof is not certain gets none, so it cannot be clicked. */
export function prove(cv: CvDocument, verdicts: Verdict[], all: Fact[]): ProvenSection[] {
  const facts = all.filter((f) => f.confirmed);
  const passed = verdicts.filter((v) => v.supported);
  const words = (used: Fact[]) => [...new Map(used.map((f) => [f.quote || f.text, f.where]))];

  // A written line: its text must be the same as in a verdict. Two jobs can share a line, so its facts must belong to this job.
  const checked = (text: string, job?: Fact): Proof | null => {
    const verdict = passed.findLast((v) => bare(v.claim) === bare(text)
      && (!job || v.fact_ids.every((id) => id === job.id || facts.find((f) => f.id === id)?.under === job.id)));
    const used = facts.filter((f) => verdict?.fact_ids.includes(f.id));
    return verdict && used.length ? { words: words(used), by: verdict.by } : null;
  };
  // A printed heading, language or detail: code takes it straight from one fact.
  const printed = (text: string, fact: Fact | undefined, asPrinted: (f: Fact) => string): Proof | null =>
    (fact && asPrinted(fact) === text ? { words: words([fact]), by: "facts" } : null);

  // Take a joined line apart into its checked pieces. If one piece is unknown, the line stays whole and without proof.
  const apart = (line: string, joiner: string, known: string[]): string[] => {
    const pieces: string[] = [];
    const longestFirst = known.filter(Boolean).sort((a, b) => b.length - a.length);
    for (let rest = line; rest; rest = rest.slice(pieces.at(-1)!.length + joiner.length)) {
      const next = longestFirst.find((k) => rest === k || rest.startsWith(k + joiner));
      if (!next) return [line];
      pieces.push(next);
    }
    return pieces.length ? pieces : [line];
  };

  return cv.sections.map(({ title, entries }) => {
    const joiner = JOINERS[title] ?? "";
    const sources = facts.filter((f) => f.kind === KINDS[title]);
    const claims = passed.map((v) => (title === "Skills" ? bare(v.claim) : v.claim));
    return { title, joiner, entries: entries.map((e, n) => {
      const key = `${title} ${n}`;
      const heading = { key, text: e.heading, proof: printed(e.heading, sources[n], asHeading) };
      const proofOf = (text: string, place: number): Proof | null => {
        if (title === "Languages") return printed(text, sources.find((f) => f.text === text), (f) => f.text);
        if (title === "Personal details") return printed(text, sources[place], (f) => f.text);
        if (title === "Experience") return heading.proof && checked(text, sources[n]);
        return checked(text);
      };
      const lines = e.lines.map((line, m) => (joiner ? apart(line, joiner, title === "Languages" ? sources.map((f) => f.text) : claims) : [line])
        .map((text, p) => ({ key: `${key} ${m} ${p}`, text, proof: proofOf(text, m) })));
      return { heading, dates: e.dates, lines };
    }) };
  });
}

/** A heading as the server prints it: title and employer, or degree and place, with a capital letter. */
function asHeading({ fixed, text }: Fact): string {
  const line = [fixed.title ?? fixed.name, fixed.employer ?? fixed.place].filter(Boolean).join(", ") || text;
  return line.charAt(0).toUpperCase() + line.slice(1);
}

const from = (where: string) => (where.startsWith("Question") ? `Your answer to ${where.toLowerCase()}` : where === "CV" ? "Your old CV" : "What you wrote on the page Your facts");
const CHECKS: Record<Proof["by"], string[]> = {
  fact_checker: ["Code compared its numbers and names with your words", "The Fact-Checker, another agent, agreed"],
  code: ["Code compared its numbers and names with your words", "These are your own words, so no second agent was needed"],
  facts: ["Code printed this straight from your facts. The Writer cannot change it"] };

/** The panel beside the CV: beside the line on a computer, from below on a phone. Before a click it says what can be done here. */
export function ProofPanel({ proof, onClose }: { proof: Proof | null; onClose: () => void }) {
  return (
    <aside id="proof" className="why" aria-live="polite">
      <div className="tell"><h2>Your words stand behind every line</h2><p>Choose a line of your CV to see what you said, where you said it, and who checked it.</p></div>
      {proof && (
        <div className="open">
          <div><h2>Where this line comes from</h2><button className="plain" onClick={onClose}>Close</button></div>
          {proof.words.map(([text, where]) => <blockquote key={text}>{text}<small>{from(where)}</small></blockquote>)}
          <ul className="checks">{[...CHECKS[proof.by], "You kept it on the page Your facts"].map((check) => <li key={check}>{check}</li>)}</ul>
        </div>
      )}
    </aside>
  );
}
