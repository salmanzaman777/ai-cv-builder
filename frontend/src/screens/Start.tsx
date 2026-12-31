import { useState, type FormEvent } from "react";
import { api } from "../api";
import { goTo, useWork } from "../hooks";
import { Button, Problem } from "../parts/Small";

const FILE_TYPES = ".pdf,.docx,.txt,.md";
const MB = 1024 * 1024;

function FileBox({ name, label, note, required = false }: { name: string; label: string; note?: string; required?: boolean }) {
  return (
    <label className="field">{label}
      <input type="file" name={name} accept={FILE_TYPES} required={required} onChange={(e) => {
        const size = e.target.files?.[0]?.size ?? 0;
        e.target.setCustomValidity(size > 4 * MB ? `This file is ${(size / MB).toFixed(1)} MB. Please send one under 4 MB.` : "");
        e.target.reportValidity();
      }} />
      {note && <small>{note}</small>}
    </label>
  );
}

/** Screen 1: pick a path and give the job description. */
export function Start({ onStarted }: { onStarted: () => void }) {
  const [path, setPath] = useState<"A" | "B">("A");
  const { busy, problem, run } = useWork();

  const send = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    for (const name of ["cv", "job"]) {
      const file = form.get(name);
      if (!(file instanceof File) || !file.size) form.delete(name); // an empty box still sends a file
    }
    void run(async () => {
      await api.guest(); // a visitor who is logged in keeps their account
      const view = await api.start(form);
      onStarted();
      goTo(`/cv/${view.id}`);
    });
  };

  return (
    <div className="start">
      <section className="hello">
        <h1>A CV for this job.<br />Nothing made up.</h1>
        <p className="lead">AI agents read the job, interview you, write your CV and check every line against your own words.</p>
        <ol className="steps">
          <li><b>Paste the job.</b> It takes about 5 minutes.</li>
          <li><b>Answer a few questions,</b> 12 at most.</li>
          <li><b>Confirm your facts,</b> then download PDF and Word.</li>
        </ol>
      </section>
      <form className="card" onSubmit={send}>
        <Problem text={problem} />
        <fieldset className="paths">
          <legend>What do you want to do?</legend>
          <label className="path"><input type="radio" name="path" checked={path === "A"} onChange={() => setPath("A")} />
            <span><b>Build from scratch</b><small>You need only the job description</small></span></label>
          <label className="path"><input type="radio" name="path" checked={path === "B"} onChange={() => setPath("B")} />
            <span><b>Optimize my CV</b><small>PDF, Word, TXT or MD, up to 4 MB</small></span></label>
        </fieldset>
        <label className="field">Your name
          <input name="name" autoComplete="name" required minLength={2} maxLength={80} />
          <small>Printed on the CV. Hidden from the AI.</small></label>
        {path === "B" && <FileBox name="cv" label="Your CV" note="A PDF from LinkedIn works too." required />}
        <label className="field">The job description
          <textarea name="job_text" rows={8} maxLength={15000} placeholder="Paste the whole job ad here" /></label>
        <details className="quiet"><summary>I have the job as a file</summary><FileBox name="job" label="PDF, Word, TXT or MD" /></details>
        <details className="quiet"><summary>I have a review code</summary>
          <label className="field">Review code<input name="review_code" autoComplete="off" maxLength={60} /></label></details>
        <div className="actions"><Button busy={busy} idle="Read this job" working="Reading the job…" /></div>
        <p className="note"><b>Your privacy.</b> Cloudflare runs the AI model and does not keep your text. Neon stores your
          session, encrypted, for 7 days or until you press Delete. Vercel runs this page. Langfuse gets times and counts,
          never your text. Please leave out other people's details, such as referees.</p>
      </form>
    </div>
  );
}
