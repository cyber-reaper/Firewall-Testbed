import { THEME_STORAGE_KEY } from "./theme-storage";

/** Runs before first paint, in <head>, so a dark-themed reload never flashes white. Kept to one
 *  statement with its own try/catch: anything that throws here blocks the page. */
const SCRIPT = `(function(){try{var t=localStorage.getItem(${JSON.stringify(THEME_STORAGE_KEY)});if(t!=="dark"&&t!=="light"){t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";}document.documentElement.classList.toggle("dark",t==="dark");}catch(e){}})();`;

export function ThemeScript() {
  // Not user input: a build-time constant string, so there is nothing here to inject.
  return <script dangerouslySetInnerHTML={{ __html: SCRIPT }} />;
}
