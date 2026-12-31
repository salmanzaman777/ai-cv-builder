// Every request to the API goes through here. The token travels in a cookie that this code cannot read.
import type { Activity, Listed, Review, Template, View } from "./types";

export class ApiError extends Error {
  constructor(readonly status: number, readonly code: string, message: string) {
    super(message);
  }
}

const LOST = "The connection was lost. Your work is saved. Please try again.";

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  let reply: Response;
  try {
    reply = await fetch(path, {
      method,
      body: form ? body : body === undefined ? undefined : JSON.stringify(body),
      headers: form || body === undefined ? {} : { "Content-Type": "application/json" },
    });
  } catch {
    throw new ApiError(0, "connection_lost", LOST);
  }
  if (reply.status === 204) return undefined as T;
  const data = await reply.json().catch(() => null);
  if (!reply.ok || data === null) {
    throw new ApiError(reply.status, data?.error ?? "unexpected", data?.message ?? "Something went wrong. Your work is saved. Please try again.");
  }
  return data as T;
}

export const api = {
  me: () => request<{ guest: boolean }>("GET", "/auth/me"),
  guest: () => request<{ guest: boolean }>("POST", "/auth/guest"),
  signUp: (email: string, password: string) => request<{ guest: boolean }>("POST", "/auth/signup", { email, password }),
  logIn: (email: string, password: string) => request<{ guest: boolean }>("POST", "/auth/login", { email, password }),
  logOut: () => request<void>("POST", "/auth/logout"),
  deleteAccount: () => request<void>("DELETE", "/auth/me"),

  start: (form: FormData) => request<View>("POST", "/sessions", form),
  list: () => request<Listed[]>("GET", "/sessions"),
  view: (id: string) => request<View>("GET", `/sessions/${id}`),
  answer: (id: string, question: number, answer: string, enough = false) =>
    request<View>("POST", `/sessions/${id}/answers`, { question, answer, enough }),
  makeCv: (id: string, review: Review) => request<View>("POST", `/sessions/${id}/cv`, review),
  makeLetter: (id: string) => request<View>("POST", `/sessions/${id}/letter`),
  carryOn: (id: string) => request<View>("POST", `/sessions/${id}/continue`),
  activity: (id: string) => request<Activity>("GET", `/sessions/${id}/activity`),
  remove: (id: string) => request<void>("DELETE", `/sessions/${id}`),
  templates: () => request<Template[]>("GET", "/templates"),
};

export const fileAddress = (id: string, name: string, template: string) =>
  `/sessions/${id}/${name}?template=${template}`;
