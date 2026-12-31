import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";
import type { Activity } from "./types";

/** Run one request at a time. Keeps the error, so the page can show it. */
export function useWork() {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const run = useCallback(async (work: () => Promise<void>) => {
    setBusy(true);
    setProblem("");
    try {
      await work();
    } catch (error) {
      setProblem(error instanceof ApiError ? error.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }, []);
  return { busy, problem, run };
}

/** Ask for the agents' progress every 3 seconds while `on` is true. */
export function useActivity(id: string, on: boolean): Activity | null {
  const [activity, setActivity] = useState<Activity | null>(null);
  useEffect(() => {
    let stopped = false;
    const look = () => api.activity(id).then((a) => !stopped && setActivity(a)).catch(() => {});
    look();
    const timer = on ? setInterval(look, 3000) : undefined;
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [id, on]);
  return activity;
}

/** The part of the address after `#`. It works without any setting on the server. */
export function useRoute(): string {
  const read = () => window.location.hash.replace(/^#/, "") || "/";
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const changed = () => {
      setRoute(read());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", changed);
    return () => window.removeEventListener("hashchange", changed);
  }, []);
  return route;
}

export const goTo = (route: string) => {
  window.location.hash = route;
};
