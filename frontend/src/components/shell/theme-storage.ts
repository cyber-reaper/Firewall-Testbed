/** The localStorage key the theme is remembered under.
 *
 *  It lives in its OWN module, with no `"use client"` directive, and that is the whole point:
 *  `theme.tsx` is a client module, and a server component that imports a plain constant out of a
 *  client module does not get the constant: it gets a client-reference proxy, whose named exports
 *  read back as `undefined`. `ThemeScript` is a server component, so importing the key from
 *  `theme.tsx` inlined `localStorage.getItem(undefined)` into the pre-paint script of every page.
 *  The script never threw and never logged; it simply read the wrong key, so a visitor who had
 *  chosen dark got the OS preference before paint and then a flash to their real choice when React
 *  hydrated, which is exactly the flash the script exists to prevent.
 */
export const THEME_STORAGE_KEY = "northwind-theme";
