"use client";

import { useCallback, useEffect, useState } from "react";

// While developing, the site runs on port 3000 and the API on 8000. The built site is
// served by the API itself, so it can use short addresses.
const BASE = process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "";

type Params = Record<string, string | number | boolean | null | undefined>;

/** Build an address, leaving out parameters without a value. */
export function buildUrl(path: string, params: Params = {}): string {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") query.set(name, String(value));
  }
  const text = query.toString();
  return BASE + path + (text ? `?${text}` : "");
}

export interface ApiState<T> {
  body: T | null;
  error: string | null;
  loading: boolean;
  retry: () => void;
}

/** Save or delete something. Throws an error whose message can be shown. */
export async function send<T>(method: "POST" | "DELETE", path: string, body?: object): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, {
      method,
      headers: body && { "Content-Type": "application/json" },
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Can't reach the API. Check that it's running, then try again.");
  }
  const answer = response.status === 204 ? null : await response.json();
  if (!response.ok) throw new Error(answer?.error?.message ?? "The request failed");
  return answer;
}

/** Load an address once. Throws an error whose message can be shown. */
export async function load<T>(url: string, signal?: AbortSignal): Promise<T> {
  let json;
  let response: Response;
  try {
    response = await fetch(url, { signal });
    json = await response.json();
  } catch {
    throw new Error("Can't reach the API. Check that it's running, then try again.");
  }
  if (!response.ok) throw new Error(json.error?.message ?? "The request failed");
  return json;
}

/** How often an open page checks for new data. */
const REFRESH_MS = 5 * 60_000;
/** Coming back to the page checks too, unless it just did. */
const FRESH_MS = 60_000;

/** Load an address, and load again when it changes. Open pages also check for new data by
 * themselves. Pass null to load nothing. */
export function useApi<T>(url: string | null): ApiState<T> {
  const [body, setBody] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(url !== null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (url === null) {
      setBody(null);
      setError(null);
      setLoading(false);
      return;
    }
    // Stops a slow old answer from replacing a newer one.
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    load<T>(url, controller.signal)
      .then((json) => {
        setBody(json);
        setLoading(false);
      })
      .catch((problem: Error) => {
        if (controller.signal.aborted) return;
        setBody(null);
        setError(problem.message);
        setLoading(false);
      });
    return () => controller.abort();
  }, [url, attempt]);

  useEffect(() => {
    if (url === null) return;
    const controller = new AbortController();
    let checked = Date.now();
    const refresh = (after: number) => {
      if (document.hidden || Date.now() - checked < after) return;
      checked = Date.now();
      load<T>(url, controller.signal)
        .then((json) => {
          if (controller.signal.aborted) return;
          setBody(json);
          setError(null);
        })
        // Keep showing what's there. The next check may work.
        .catch(() => {});
    };
    const timer = setInterval(() => refresh(0), REFRESH_MS);
    const onReturn = () => refresh(FRESH_MS);
    document.addEventListener("visibilitychange", onReturn);
    window.addEventListener("focus", onReturn);
    return () => {
      controller.abort();
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onReturn);
      window.removeEventListener("focus", onReturn);
    };
  }, [url]);

  const retry = useCallback(() => setAttempt((count) => count + 1), []);
  return { body, error, loading, retry };
}
