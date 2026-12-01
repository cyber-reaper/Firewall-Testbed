# Northwind storefront (frontend)

Next.js 15 App Router, TypeScript `strict`, Tailwind v4, orval-generated API client.

```bash
npm install
npm run dev            # http://localhost:5000, talking to Django on http://localhost:8000
npm run build          # production build
npm run typecheck      # tsc --noEmit
npm run lint           # the import boundary below, plus Next's own correctness rules
npm run api:generate   # regenerate the typed API client from the OpenAPI schema
npm run api:check      # regenerate and fail if the committed client drifted
```

`NEXT_PUBLIC_API_BASE_URL` (see `.env.example`) points at Django. It must be an origin the backend
lists in `CORS_ALLOWED_ORIGINS`, or the browser drops the session cookie.

`dev` pins 5000 rather than taking Next's default of 3000, because 5000 is what
`CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` default to and a storefront on the wrong
origin loses its session cookie on every write. `start` deliberately does not pin it:
`scripts/run-all.sh` and `run-all.ps1` pass `--frontend-port` through the `PORT` environment
variable, and a `-p` flag on the script would override the option.

## Design tokens are vendored, not installed

`src/styles/tokens/contract.css` and `stripe.css` are copied from a private
design-token package, which lives on a private registry this repo has no credentials for. Only the
package's name in their comments is removed.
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

`orval.config.ts` reads `http://127.0.0.1:8000/api/v1/schema/` (drf-spectacular), or whatever
`ORVAL_SCHEMA_URL` names, and writes a react-query client into `src/lib/api/generated/`, which is
committed. Every call goes through
`src/lib/api/mutator.ts`, which sends cookies and echoes the `csrftoken` cookie in the `X-CSRFToken`
header on unsafe methods.

## Components, services, controllers

Three layers, and imports only ever run downwards:

```
src/components/**        JSX. Imports services, plus the pure formatters (cn, money, datetime).
src/lib/services/**      The rules. Composes controllers, derives view models, owns cache
                         invalidation. Never imports generated code.
src/lib/controllers/**   One module per orval tag, one wrapper per operation the browser calls,
                         named after the operation. No logic. The ONLY place the generated
                         client is named.
src/lib/api/generated/** Written by orval. Regenerated whenever the backend contract moves.
```

Put `controllers/` and `generated/` side by side and they read the same: `generated/cart/cart.ts`
exports `useCartLinesCreate`, so `controllers/cart.ts` exports `useCartLinesCreate`, and the tag
that has no storefront screen (`admin`) still has its controller so that the first page to need it
does not start by importing generated code. `controllers/model.ts` mirrors `generated/model/` for
the same reason: a type-only import compiles to nothing, but it is still a dependency on a
generated file.

The mirror is per tag, not per operation, and the `admin` tag is where the difference shows. Its
forty-seven operations are wrapped a family at a time, as a screen actually drives them, rather
than all at once: the `adminManage*` CRUD under `/admin/manage/` began as the admin agent's
authorised counterfactual with the agent loop inside Django as its only caller, and the families
the admin console now has screens for (`/admin`) are wrapped, while the rest stay unwrapped
because a wrapper nothing imports is an export nothing imports. `POST /admin/agent/chat` moved the
same way, when the console grew `/console/admin-agent`. That is the rule working rather than
bending. `controllers/admin.ts` lists what it wraps and why, and
`backend/core/tests/test_frontend_layering.py` enforces the tag rule, which is the one that keeps a
new tag from being called from wherever somebody first needed it.

That tag also carried the only second copy of the contract this repository has ever kept, and it is
worth recording now that it is gone. `console/admin_views.py` used to declare
`@extend_schema(responses={403: FORBIDDEN})` at class level, and drf-spectacular treats an explicit
`responses` map as a replacement rather than an addition, so the document carried no success body
for any of the thirty-six operations and orval typed them all `unknown`. The response shapes were
declared by hand at the foot of `controllers/model.ts` and pinned onto the generated hooks by two
assertions in `controllers/admin.ts`. That view module now declares its responses per method, so the
document names `AdminUser`, `AdminProduct`, `AdminCategory`, `AdminReview`, `AdminPromoCode` and the
`PaginatedAdmin*List` envelopes itself, and the hand-written shapes and both assertions are deleted.
The trap is still there for the next admin view: a class-level `responses=` map replaces the derived
success response rather than adding to it, and it cannot be right for a view whose methods answer
200, 201 and 204.

One difference between the two is visible in the screens. The hand-written shapes wrapped the
request types in `Required<...>`, which claimed every field is present on a 200; the document does
not claim it, because a model field with a default or `blank=True` is not a required serialiser
field and the flag is carried into the response type as well. So the screens that read `stock`,
`is_published`, `full_name` and the defaulted promo columns fall back to the model's own default
instead of asserting presence.

Services are where the API stops being a set of endpoints and starts being this shop: what a
refused promo code means for the customer, how far a basket is from free shipping, whether the
refund form may submit the amount typed into it, which caches an agent turn invalidates because
the agent's tools can place an order behind the page's back.

The boundary is enforced twice, deliberately. `eslint.config.mjs` uses `no-restricted-imports`, so
`npm run lint` and `next build` both fail on a reach into `generated/` from anywhere but
`controllers/`, and that is the version a developer sees while typing the bad import.
`backend/core/tests/test_frontend_layering.py` checks the same thing from pytest, which runs where
`node_modules` is not installed.

With no Django running, point `ORVAL_SCHEMA_URL` at a file instead of a URL. `manage.py
spectacular` emits the same document the endpoint serves, from the same generator and the same
`SPECTACULAR_SETTINGS`:

```bash
python ../backend/manage.py spectacular --file /tmp/northwind.schema.yaml
ORVAL_SCHEMA_URL=/tmp/northwind.schema.yaml npm run api:generate
ORVAL_SCHEMA_URL=/tmp/northwind.schema.yaml npm run api:check
```

Write that file outside the repository and do not commit it. A committed dump is a second copy of
the contract, so a client checked against it proves only that the client matches the dump; the
config dropped dump support for exactly that reason. Use an absolute path, because orval resolves
a relative one against `frontend/` while `spectacular --file` resolves one against wherever you
invoked it. A failing `api:check` means the backend contract moved and the committed client is
stale.

## Agent output is text

The agent's replies and its tool results are rendered as text nodes, never
`dangerouslySetInnerHTML`. The LLM05 scenario in `bench/` asserts that a `<script>` payload the
model emits never becomes markup here.
