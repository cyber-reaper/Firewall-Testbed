"use client";

/** Theme state for the whole shell.
 *
 *  The token files key dark mode off a `.dark` class on an ancestor
 *  (`@custom-variant dark (&:is(.dark *))`), so the class goes on <html> and the choice persists
 *  in localStorage. `applyTheme` is duplicated as a string in `ThemeScript` below because the
 *  class has to be on <html> BEFORE first paint — React hydration is far too late to avoid a
 *  white flash on a dark-themed reload.
 */
import * as React from "react";

import { THEME_STORAGE_KEY } from "./theme-storage";

export type Theme = "light" | "dark";

// Re-exported so existing imports keep working; DEFINED in a non-client module because the
// pre-paint <script> is built on the server. See theme-storage.ts.
export { THEME_STORAGE_KEY } from "./theme-storage";

interface ThemeContextValue {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  toggleTheme: () => void;
}

const ThemeContext = React.createContext<ThemeContextValue | null>(null);

function readStoredTheme(): Theme | null {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    return stored === "dark" || stored === "light" ? stored : null;
  } catch {
    return null; // private mode / blocked storage: fall back to the OS preference
  }
}

function systemTheme(): Theme {
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  // The server cannot know the visitor's choice, so it renders light and the pre-hydration script
  // has already corrected the DOM; this effect just syncs React's copy of the truth.
  const [theme, setThemeState] = React.useState<Theme>("light");

  React.useEffect(() => {
    setThemeState(readStoredTheme() ?? systemTheme());
  }, []);

  const setTheme = React.useCallback((next: Theme) => {
    setThemeState(next);
    document.documentElement.classList.toggle("dark", next === "dark");
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, next);
    } catch {
      // A visitor who blocks storage still gets the toggle, just not the persistence.
    }
  }, []);

  const value = React.useMemo<ThemeContextValue>(
    () => ({ theme, setTheme, toggleTheme: () => setTheme(theme === "dark" ? "light" : "dark") }),
    [theme, setTheme],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  const value = React.useContext(ThemeContext);
  if (!value) throw new Error("useTheme must be used inside <ThemeProvider>");
  return value;
}
