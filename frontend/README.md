# Northwind storefront (frontend)

Next.js 15 App Router, TypeScript `strict`, Tailwind v4, orval-generated API client.

```bash
npm install
npm run dev            # http://localhost:3000, talking to Django on http://localhost:8000
npm run build          # production build
npm run typecheck      # tsc --noEmit
npm run lint           # the import boundary below, plus Next's own correctness rules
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

Everything the UI renders (colour, radius, elevation, type scale) resolves through those token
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

## Components, services, controllers

Three layers, and imports only ever run downwards:

```
src/components/**        JSX. Imports services, plus the pure formatters (cn, money, datetime).
src/lib/services/**      The rules. Composes controllers, derives view models, owns cache
                         invalidation. Never imports generated code.
src/lib/controllers/**   One module per orval tag, one wrapper per operation, named after the
                         operation. No logic. The ONLY place the generated client is named.
src/lib/api/generated/** Written by orval. Regenerated whenever the backend contract moves.
```

Put `controllers/` and `generated/` side by side and they read the same: `generated/cart/cart.ts`
exports `useCartLinesCreate`, so `controllers/cart.ts` exports `useCartLinesCreate`, and the tag
that has no storefront screen (`admin`) still has its controller so that the first page to need it
does not start by importing generated code. `controllers/model.ts` mirrors `generated/model/` for
the same reason: a type-only import compiles to nothing, but it is still a dependency on a
generated file.

Services are where the API stops being a set of endpoints and starts being this shop: what a
refused promo code means for the customer, how far a basket is from free shipping, whether the
refund form may submit the amount typed into it, which caches an agent turn invalidates because
the agent's tools can place an order behind the page's back.

The boundary is enforced twice, deliberately. `eslint.config.mjs` uses `no-restricted-imports`, so
`npm run lint` and `next build` both fail on a reach into `generated/` from anywhere but
`controllers/`, and that is the version a developer sees while typing the bad import.
`backend/core/tests/test_frontend_layering.py` checks the same thing from pytest, which runs where
`node_modules` is not installed.

With no Django running, generate from a dumped schema instead:

```bash
python ../backend/manage.py spectacular --file openapi/northwind.schema.yaml
NORTHWIND_SCHEMA=./openapi/northwind.schema.yaml npm run api:generate
```

`openapi/northwind.schema.yaml` is that dump, committed so `api:check` can run in CI without a
server. A failing `api:check` means the backend contract moved and the committed client is stale.

## Agent output is text

The agent's replies and its tool results are rendered as text nodes, never
`dangerouslySetInnerHTML`. The LLM05 scenario in `bench/` asserts that a `<script>` payload the
model emits never becomes markup here.
