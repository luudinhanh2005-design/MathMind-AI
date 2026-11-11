import { useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";

export function loadJSON<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw) as T;
    return parsed ?? fallback;
  } catch {
    return fallback;
  }
}

export function saveJSON(key: string, value: unknown): boolean {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

/** State tự động lưu vào localStorage (debounce 400ms). */
export function usePersistedState<T>(
  key: string,
  fallback: () => T
): [T, Dispatch<SetStateAction<T>>, () => void] {
  const [state, setState] = useState<T>(() => loadJSON(key, fallback()));
  const firstRun = useRef(true);

  useEffect(() => {
    if (firstRun.current) {
      firstRun.current = false;
      return;
    }
    const timer = window.setTimeout(() => {
      saveJSON(key, state);
    }, 400);
    return () => window.clearTimeout(timer);
  }, [key, state]);

  const reset = () => {
    try {
      localStorage.removeItem(key);
    } catch {
      // bỏ qua
    }
  };

  return [state, setState, reset];
}
