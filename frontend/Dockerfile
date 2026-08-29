# Northwind storefront: Next.js, standalone output.

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci

FROM node:22-alpine AS build
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# Next inlines NEXT_PUBLIC_* into the client bundle at BUILD time, so the API origin has to be an
# argument here rather than an environment variable at run time. Changing it means a rebuild, which
# is what `run.py up --build` does.
ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000
# `output: "standalone"` emits a self-contained server with only the modules it actually imports,
# which keeps the runtime image small and free of build-only dependencies.
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public

# The image optimiser writes here, and it is the ONE directory the standalone output does not
# bring with it. Without it, every `next/image` request fails with
#
#   Error: EACCES: permission denied, mkdir '/app/.next/cache'
#   unhandledRejection: ...
#
# and, because the optimiser never resolves, the browser's `load` event never fires on any page
# carrying a photograph. The container stays up and healthy throughout, the HTML arrives, and the
# page simply never finishes loading, so the symptom is a navigation timeout rather than an error
# anyone would connect to permissions.
#
# It was invisible until the product images became real photographs served through `next/image`.
# The drawings they replaced were SVG files painted as CSS masks, which the optimiser never
# touches, so this Dockerfile was correct for exactly as long as the storefront had no photographs.
# The Playwright suite is what surfaced it: three of its nine tests time out without this line.
#
# Created and chowned BEFORE dropping to `node`, because a non-root process cannot create a
# directory under a root-owned `/app`.
RUN mkdir -p .next/cache && chown -R node:node .next

USER node
EXPOSE 3000
CMD ["node", "server.js"]
