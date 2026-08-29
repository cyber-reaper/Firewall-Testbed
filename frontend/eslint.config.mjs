/**
 * One rule, and it is an architectural one.
 *
 * The React components import services, the services compose controllers, and
 * `src/lib/controllers/` is the only directory that may name a symbol out of
 * `src/lib/api/generated/`. That last clause is the part a refactor breaks silently: orval's hooks
 * are convenient, importing one directly compiles, and the page that does it is coupled to a file
 * that is rewritten whenever the backend schema moves. So the boundary is enforced rather than
 * described in a README.
 *
 * `no-restricted-imports` covers `import`, `import type` and re-export (`export ... from`), which
 * is why a type-only reach into `generated/model` fails too. A type import compiles to nothing,
 * but it is still a dependency on generated code, and a boundary with an exception in it is not a
 * boundary. `src/lib/controllers/` is the single exemption, and the generated tree is exempt from
 * its own rule because orval writes those cross-references itself.
 *
 * Beyond that, the config carries only Next's own correctness rules. Formatting and code style are
 * not linted: `tsc --noEmit` under `strict` is the type gate, and a style ruleset would mostly be
 * an argument with a generated tree that no human edits.
 */
import next from "@next/eslint-plugin-next";
import tseslint from "@typescript-eslint/parser";

const RESTRICTED = [
  // Through the `@/` alias tsconfig maps to `src/`, and relatively, which is what an editor's
  // auto-import offers first.
  "@/lib/api/generated/*",
  "**/api/generated",
  "**/api/generated/*",
  "**/api/generated/*/*",
];

const MESSAGE =
  "The generated API client is reachable only from src/lib/controllers/. Import the service " +
  "that owns this call (src/lib/services/), or add the controller wrapper it is missing.";

export default [
  { ignores: ["node_modules/**", ".next/**", "next-env.d.ts", "src/lib/api/generated/**"] },
  {
    // Registered without a `files` filter on purpose: `next build` runs this config and looks for
    // its plugin in the configuration that applies to the config file itself. Scoped to `src/`, the
    // plugin is invisible to that check and every build prints a warning about it. The empty rule
    // set is required too: having found the plugin, the same code reads `rules` off that config and
    // fails on the undefined it would otherwise get.
    plugins: { "@next/next": next },
    rules: {},
  },
  {
    files: ["src/**/*.ts", "src/**/*.tsx"],
    languageOptions: {
      parser: tseslint,
      parserOptions: { ecmaVersion: "latest", sourceType: "module" },
    },
    rules: {
      ...next.configs.recommended.rules,
      "no-restricted-imports": [
        "error",
        { patterns: [{ group: RESTRICTED, message: MESSAGE }] },
      ],
    },
  },
  {
    // The controllers exist to name those symbols. Nothing else may.
    files: ["src/lib/controllers/**/*.ts"],
    rules: { "no-restricted-imports": "off" },
  },
];
