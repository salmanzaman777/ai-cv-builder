import { useState, type FormEvent } from "react";
import { api } from "../api";
import type { Visitor } from "../App";
import { goTo, useWork } from "../hooks";
import { Button, Problem } from "../parts/Small";

/** Log in or sign up. An account only lets a person reach their CVs from another device. */
export function Account({ visitor, onChange }: { visitor: Visitor; onChange: () => Promise<void> }) {
  const [isNew, setIsNew] = useState(false);
  const { busy, problem, run } = useWork();

  if (visitor === "member") {
    return <section className="card narrow"><h1>You are logged in</h1><a className="button" href="#/mine">See my CVs</a></section>;
  }
  const send = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email")), password = String(form.get("password"));
    void run(async () => {
      await (isNew ? api.signUp(email, password) : api.logIn(email, password));
      await onChange();
      goTo("/mine");
    });
  };
  return (
    <form className="card narrow" onSubmit={send}>
      <h1>{isNew ? "Open an account" : "Log in"}</h1>
      <p className="lead">You do not need an account. It lets you open your CVs on another device.</p>
      <Problem text={problem} />
      <label className="field">Email<input name="email" type="email" autoComplete="email" required maxLength={200} /></label>
      <label className="field">Password
        <input name="password" type="password" autoComplete={isNew ? "new-password" : "current-password"} required minLength={isNew ? 10 : 1} maxLength={200} />
        {isNew && <small>At least 10 characters. A few random words work well.</small>}</label>
      <div className="actions"><Button busy={busy} idle={isNew ? "Open my account" : "Log in"} working="One moment…" /></div>
      <button type="button" className="link" onClick={() => setIsNew(!isNew)}>{isNew ? "I already have an account" : "I am new here"}</button>
      {isNew && <p className="note">I keep a fingerprint of your email, not the address, so I cannot send you mail or reset a forgotten password.
        CVs that you made as a guest in this browser move into your account.</p>}
    </form>
  );
}
