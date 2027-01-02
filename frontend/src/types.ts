// The shapes that the API sends. They match app/schemas.py and app/service.py.

export type Status = "matched" | "transferable" | "missing";
export type Stage = "interview" | "review" | "working" | "stopped" | "done";
export type Mark = "same" | "removed" | "added";
export type Kind = "job" | "duty" | "skill" | "education" | "certificate" | "project" | "language" | "personal" | "other";

export interface Match { id: string; need: string; must_have: boolean; status: Status; reason: string }
export interface Question { number: number; of_up_to: number; text: string; why: string; note: string }
export interface Chat { question: string; answer: string; saved: string[] }
export interface Fact {
  id: string; kind: Kind; text: string; fixed: Record<string, string>; where: string; confirmed: boolean; contradicts: string;
  quote?: string; under?: string; // the person's own words, and the job that this fact belongs to
}
export interface Contact { name: string; email: string; phone: string; place: string; link: string }
export interface Score {
  total: number; parts: Record<string, number>; out_of: Record<string, number>; matched: string[]; missing: string[];
}
export interface Part { text: string; mark: Mark }
export interface Row {
  section: string; under: string; kind: "same" | "changed" | "added" | "removed"; old: Part[]; new: Part[]; why: string; source: string;
}
export interface Change { type: string; old: string; new: string; why: string }
export interface Report {
  removed: string[]; score_before: Score | null; score_after: Score; changes: Change[]; side_by_side: Row[];
  weak_match: boolean; must_matched: number; must_total: number; pages: number;
}
export interface Entry { heading: string; dates: string; lines: string[] }
export interface CvDocument { name: string; contact: string[]; sections: { title: string; entries: Entry[] }[] }
export interface Letter { paragraphs: string[]; removed: string[] }

export interface View {
  id: string; path: "A" | "B"; stage: Stage; role: string; question: Question | null; open_topics: number; chat: Chat[];
  gap_analysis: Match[]; weak_match: boolean; facts: Fact[]; contact: Partial<Contact>;
  report: Report | null; document: CvDocument | null; letter: Letter | null;
}

export interface Step { who: string; said: string; agent: boolean; seconds?: number }
export interface Verdict { claim: string; fact_ids: string[]; supported: boolean; reason: string; by: "code" | "fact_checker"; attempt: number }
export interface Activity { stage: Stage; steps: Step[]; verdicts: Verdict[]; letter_verdicts: Verdict[] }

export interface Listed { id: string; path: "A" | "B"; created_at: string; role: string; stage: Stage; score: number | null }
export interface Template { id: string; title: string; about: string }
export interface FactChange { id: string; confirmed: boolean; text?: string; fixed?: Record<string, string> }
export interface Review { contact: Contact; facts: FactChange[]; added: string[] }
