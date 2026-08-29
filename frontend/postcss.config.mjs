/** Tailwind v4 is a PostCSS plugin; there is no tailwind.config, because the theme lives in the
 *  vendored token files under src/styles/tokens/. */
const config = {
  plugins: { "@tailwindcss/postcss": {} },
};

export default config;
