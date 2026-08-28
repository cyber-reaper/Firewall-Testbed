# Northwind storefront (frontend)

Next.js 15 App Router, TypeScript `strict`, Tailwind v4, orval-generated API client.

```bash
npm install
npm run dev            # http://localhost:3000, talking to Django on http://localhost:8000
npm run build          # production build
npm run typecheck      # tsc --noEmit
npm run api:generate   # regenerate the typed API client from the OpenAPI schema
npm run api:check      # regenerate and fail if the committed client drifted
```

`NEXT_PUBLIC_API_BASE_URL` (see `.env.example`) points at Django. It must be an origin the backend
lists in `CORS_ALLOWED_ORIGINS`, or the browser drops the session cookie.

## Design tokens are vendored, not installed

`src/styles/tokens/contract.css` and `stripe.css` are copied verbatim from
`@polarstrike-core/tokens`, which lives on a private registry this repo has no credentials for.
Re-copy both files when that package changes; never edit them here. `globals.css` is only

```css
@import "tailwindcss";
@import "./tokens/stripe.css";
```

Everything the UI renders — colour, radius, elevation, type scale — resolves through those token
vars. IBM Plex Sans and Mono are bound in `src/app/layout.tsx` to `--font-sans-ui` and
`--font-mono-data`, the two names the contract reads; renaming either silently drops the surface to
system fonts. The shell carries `data-product="ai-firewall"`, which rebinds `--primary` to the
product's emerald accent, and dark mode is the `.dark` class on `<html>`, set before first paint by
`ThemeScript` and persisted in `localStorage`.

## The API client is generated

`orval.config.ts` reads `http://127.0.0.1:8000/api/v1/schema/` (drf-spectacular) and writes a
react-query client into `src/lib/api/generated/`, which is committed. Every call goes through
`src/lib/api/mutator.ts`, which sends cookies and echoes the `csrftoken` cookie in the `X-CSRFToken`
header on unsafe methods.

With no Django running, generate from a dumped schema instead:

```bash
python ../backend/manage.py spectacular --file openapi/northwind.schema.yaml
NORTHWIND_SCHEMA=./openapi/northwind.schema.yaml npm run api:generate
```

`openapi/northwind.schema.yaml` is that dump, committed so `api:check` can run in CI without a
server. A failing `api:check` means the backend contract moved and the committed client is stale.

## Agent output is text

The agent's replies and its tool results are rendered as text nodes — never
`dangerouslySetInnerHTML`. The LLM05 scenario in `bench/` asserts that a `<script>` payload the
model emits never becomes markup here.
