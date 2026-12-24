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

/** Load an address, and load again when it changes. Pass null to load nothing. */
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
    fetch(url, { signal: controller.signal })
      .then(async (response) => {
        const json = await response.json();
        if (!response.ok) throw new Error(json.error?.message ?? "The request failed");
        setBody(json);
        setLoading(false);
      })
      .catch((problem: unknown) => {
        if (controller.signal.aborted) return;
        // Browsers report an unreachable server as a TypeError.
        const unreachable = problem instanceof TypeError || problem instanceof SyntaxError;
        setBody(null);
        setError(
          unreachable
            ? "Can't reach the API. Check that it's running, then try again."
            : (problem as Error).message,
        );
        setLoading(false);
      });
    return () => controller.abort();
  }, [url, attempt]);

  const retry = useCallback(() => setAttempt((count) => count + 1), []);
  return { body, error, loading, retry };
}
