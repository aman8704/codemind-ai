import { useEffect, useSyncExternalStore } from "react";

export type Theme = "light" | "dark" | "system";
const KEY = "codemind.theme"; // also read by the inline script in index.html
const listeners = new Set<() => void>();
const media = () => window.matchMedia?.("(prefers-color-scheme: dark)");

export function readTheme(): Theme {
  const saved = localStorage.getItem(KEY);
  return saved === "light" || saved === "dark" ? saved : "system";
}

export const isDark = (theme: Theme, systemDark: boolean) =>
  theme === "dark" || (theme === "system" && systemDark);

function apply() {
  document.documentElement.classList.toggle("dark", isDark(readTheme(), !!media()?.matches));
  listeners.forEach((notify) => notify());
}

export function setTheme(theme: Theme) {
  localStorage.setItem(KEY, theme);
  apply();
}

function subscribe(notify: () => void) {
  listeners.add(notify);
  return () => listeners.delete(notify);
}

export const useTheme = () => useSyncExternalStore(subscribe, readTheme);

/** True when the page is currently drawn dark, whichever way that was chosen. */
export const useDarkMode = () =>
  useSyncExternalStore(subscribe, () => document.documentElement.classList.contains("dark"));

/** Follow the operating system while "system" is selected. */
export function useThemeSync() {
  useEffect(() => {
    apply();
    const query = media();
    query?.addEventListener("change", apply);
    return () => query?.removeEventListener("change", apply);
  }, []);
}
