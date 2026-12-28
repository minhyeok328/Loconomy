FROM node:24.24.0-bookworm-slim AS build
WORKDIR /workspace
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm install --global pnpm@11.25.0
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/frontend/package.json apps/frontend/package.json
RUN pnpm install --frozen-lockfile
COPY apps/frontend/ apps/frontend/
COPY assets/branding/logo.png assets/branding/logo.png
RUN pnpm --filter @loconomy/frontend build
ENV NODE_ENV=production
USER node
EXPOSE 3000
CMD ["pnpm", "--filter", "@loconomy/frontend", "start", "--hostname", "0.0.0.0"]
