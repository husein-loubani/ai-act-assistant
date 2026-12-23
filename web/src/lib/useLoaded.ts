"use client";

import { useCallback, useEffect, useState } from "react";
import { getJson } from "./api";

type State<T> = { path: string | null; data?: T; error?: string };

/** What a path returned. Successes are remembered, failures are tried again. */
const remembered = new Map<string, unknown>();

export function useLoaded<T>(path: string | null, { fresh = false } = {}) {
  const [state, setState] = useState<State<T>>({ path: null });
  const [attempt, setAttempt] = useState(0);
  const known = !fresh && path !== null ? (remembered.get(path) as T | undefined) : undefined;

  useEffect(() => {
    if (path === null || known !== undefined) return;
    let current = true;
    getJson<T>(path).then(
      (data) => {
        if (!fresh) remembered.set(path, data);
        if (current) setState({ path, data });
      },
      (error: Error) => current && setState({ path, error: error.message }),
    );
    return () => {
      current = false;
    };
  }, [path, known, fresh, attempt]);

  const retry = useCallback(() => {
    setState({ path: null });
    setAttempt((count) => count + 1);
  }, []);
  const own = state.path === path ? state : undefined;
  return { data: known ?? own?.data, error: own?.error, retry };
}
