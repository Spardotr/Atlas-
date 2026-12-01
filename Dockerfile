# Frontend for Railway: the Vite build connected to the API, served by Caddy.
# Caddy also forwards /api/* to the backend over Railway's private network (BACKEND_URL),
# so the browser only talks to this domain: no CORS, and the session cookie is first-party.

FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build:api

FROM caddy:2-alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist /srv
