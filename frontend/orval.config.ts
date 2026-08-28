import { defineConfig } from "orval";

/** The typed API client is GENERATED, never hand-written: the OpenAPI document Django emits from
 *  drf-spectacular is the contract, so a backend field that moves breaks `npm run api:check`
 *  instead of breaking a page at runtime.
 *
 *  Input defaults to the live server. `NORTHWIND_SCHEMA` overrides it with a path or URL — used by
 *  CI (and by anyone regenerating without a running Django) to point at a dumped schema:
 *      python backend/manage.py spectacular --file openapi/northwind.schema.yaml
 */
const schema = process.env.NORTHWIND_SCHEMA ?? "http://127.0.0.1:8000/api/v1/schema/";

export default defineConfig({
  northwind: {
    input: { target: schema },
    output: {
      mode: "tags-split",
      target: "src/lib/api/generated/northwind.ts",
      schemas: "src/lib/api/generated/model",
      client: "react-query",
      httpClient: "axios",
      // A clean regeneration is what makes drift detectable: a removed endpoint has to disappear
      // from the tree, not linger as a stale file that still compiles.
      clean: true,
      indexFiles: true,
      biome: false,
      prettier: false,
      override: {
        mutator: { path: "./src/lib/api/mutator.ts", name: "customInstance" },
        query: { useQuery: true, useMutation: true, signal: true },
      },
    },
  },
});
