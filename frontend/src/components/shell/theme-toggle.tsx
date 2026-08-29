"use client";

import { Button } from "@/components/ui/button";
import { DarkThemeIcon, LightThemeIcon } from "@/components/ui/icon";

import { useTheme } from "./theme";

export function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={toggleTheme}
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
    >
      {/* The button already carries the label, so the glyph inside it is decorative: naming it
          here as well would have a screen reader read the control out twice. */}
      {theme === "dark" ? <LightThemeIcon className="text-body" /> : <DarkThemeIcon className="text-body" />}
    </Button>
  );
}
