import { useState, type FormEvent } from "react";
import { api } from "../api";
import { goTo, useWork } from "../hooks";
import small from "../images/applicant-900.webp";
import medium from "../images/applicant-1600.webp";
import large from "../images/applicant-2400.webp";
import { Button, Problem, Sweep } from "../parts/Small";

const FILE_TYPES = ".pdf,.docx,.txt,.md";
const MB = 1024 * 1024;

function FileBox({ name, label, note, required = false, next = false }: {
  name: string; label: string; note?: string; required?: boolean; next?: boolean;
}) {
  return (
    <label className="field">{label}
      <span className="box">
        <input type="file" name={name} accept={FILE_TYPES} required={required} onChange={(e) => {
          const size = e.target.files?.[0]?.size ?? 0;
          e.target.setCustomValidity(size > 4 * MB ? `This file is ${(size / MB).toFixed(1)} MB. Please send one under 4 MB.` : "");
          e.target.reportValidity();
        }} />
        {next && <Sweep />}
      </span>
      {note && <small>{note}</small>}
    </label>
  );
}

/** Screen 1: pick a path and give the job description. */
export function Start({ onStarted }: { onStarted: () => void }) {
  const [path, setPath] = useState<"A" | "B">("A");
  const [given, setGiven] = useState<string[]>([]); // the names of the boxes that hold something
  const { busy, problem, run } = useWork();

  // The first thing that is still missing. The light shows it.
  const next = path === "B" && !given.includes("cv") ? "cv" : !given.includes("job_text") && !given.includes("job") ? "job_text"
    : !given.includes("name") ? "name" : "send";
  const look = (event: FormEvent<HTMLFormElement>) => {
    const boxes = [...event.currentTarget.elements] as HTMLInputElement[];
    setGiven(boxes.filter((box) => (box.files ? box.files.length : box.value?.trim())).map((box) => box.name));
  };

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
    <>
      <section className="hero">
        <div className="photo">
          <img src={medium} srcSet={`${small} 900w, ${medium} 1600w, ${large} 2400w`} sizes="(min-width: 1000px) 84vw, 100vw" width={1600} height={1034}
            fetchPriority="high" alt="A smiling applicant at a laptop. Beside it, the finished CV on a tablet and the cover letter on a phone." />
          <p className="proof"><b>Checked against Sana's own words</b></p>
        </div>
        <div className="words">
          <h1>A CV for this job.<br />Nothing made up.</h1>
          <p>AI agents read the job, interview you, write your CV and check every line against your own words.</p>
        </div>
      </section>
      <form className="launch" onSubmit={send} onChange={look}>
        <div>
          <fieldset><legend>What do you want to do?</legend>
            <label className="path"><input type="radio" name="path" checked={path === "A"} onChange={() => setPath("A")} />
              <span><b>Build from scratch</b><small>You need only the job description</small></span></label>
            <label className="path"><input type="radio" name="path" checked={path === "B"} onChange={() => setPath("B")} />
              <span><b>Optimize my CV</b><small>PDF, Word, TXT or MD, up to 4 MB</small></span></label>
          </fieldset>
          {path === "B" && <FileBox name="cv" label="Your CV" note="A PDF from LinkedIn works too." required next={next === "cv"} />}
        </div>
        <div className="job">
          <label className="field">The job description
            <span className="box"><textarea name="job_text" rows={5} maxLength={15000} placeholder="Paste the whole job ad here" />
              {next === "job_text" && <Sweep />}</span></label>
          <details className="quiet"><summary>I have the job as a file</summary><FileBox name="job" label="PDF, Word, TXT or MD" /></details>
        </div>
        <div>
          <label className="field"><span>Your name <small>Printed on the CV. Hidden from the AI.</small></span>
            <span className="box"><input name="name" autoComplete="name" required minLength={2} maxLength={80} />
              {next === "name" && <Sweep />}</span></label>
          <Button busy={busy} idle={<>Read this job{next === "send" && <Sweep />}</>} working="Reading the job…" />
          <details className="quiet"><summary>I have a review code</summary>
            <label className="field">Review code<input name="review_code" autoComplete="off" maxLength={60} /></label></details>
          <Problem text={problem} />
        </div>
      </form>
      <figure className="example">
        <figcaption>How one line is made. Sana is an invented person.</figcaption>
        <blockquote>“Our monthly bill run used to take two days. I changed the steps, and now it takes about five hours.”</blockquote>
        <p className="thread">Checked against these words</p>
        <p className="printed">Cut the monthly bill run from two days to about five hours.</p>
      </figure>
      <section className="promise" aria-label="Good to know">
        <p><b>About 5 minutes</b>12 questions at most.</p>
        <p><b>Two files</b>You get a PDF and a Word file.</p>
        <p><b>Your privacy</b>Cloudflare runs the AI model and does not keep your text. Neon stores your session, encrypted, for 7 days or until
          you press Delete. Vercel runs this page. Langfuse gets times and counts, never your text. Please leave out other people's details,
          such as referees.</p>
      </section>
    </>
  );
}
