import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { goTo, useRoute } from "./hooks";
import { Account } from "./screens/Account";
import { MyCvs } from "./screens/MyCvs";
import { Session } from "./screens/Session";
import { Start } from "./screens/Start";

export type Visitor = "nobody" | "guest" | "member";

/** The frame around every screen. The address decides which screen is shown. */
export function App() {
  const route = useRoute();
  const [visitor, setVisitor] = useState<Visitor>("nobody");
  const look = useCallback(async () => {
    const me = await api.me().catch(() => null);
    setVisitor(me === null ? "nobody" : me.guest ? "guest" : "member");
  }, []);
  useEffect(() => void look(), [look]);
  useEffect(() => { window.scrollTo(0, 0); }, [route]);

  const logOut = async () => {
    await api.logOut().catch(() => {});
    setVisitor("nobody");
    goTo("/");
  };
  const session = route.match(/^\/cv\/([\w-]+)$/)?.[1];

  return (
    <>
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}>Skip to the content</a>
      <header className="top">
        <a className="brand" href="#/"><Mark />True CV</a>
        <nav>
          {visitor !== "nobody" && <a href="#/mine">My CVs</a>}
          {visitor === "member" ? <button className="link" onClick={logOut}>Log out</button> : <a href="#/account">Log in</a>}
        </nav>
      </header>
      <main id="main" tabIndex={-1}>
        {session ? <Session key={session} id={session} visitor={visitor} />
          : route === "/mine" ? <MyCvs visitor={visitor} onGone={look} />
          : route === "/account" ? <Account visitor={visitor} onChange={look} />
          : <Start onStarted={look} />}
      </main>
    </>
  );
}

/** The sign of the app: lines of a CV, and one that is checked. */
function Mark() {
  return <svg className="mark" viewBox="0 0 22 22" aria-hidden="true"><path d="M2 5h18M2 11h8M2 17h6M12 15.5l3 3 6-7" /></svg>;
}
