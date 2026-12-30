FROM node:22-bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium \
    ffmpeg \
    fonts-dejavu-core \
    fonts-noto-core \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && corepack enable && corepack prepare pnpm@10.0.0 --activate

ENV REMOTION_CHROME_EXECUTABLE=/usr/bin/chromium

WORKDIR /workspace

COPY pnpm-workspace.yaml pnpm-lock.yaml package.json tsconfig.base.json ./
COPY packages/design-system/package.json ./packages/design-system/package.json
COPY packages/subject-packs/package.json ./packages/subject-packs/package.json
COPY apps/renderer/package.json ./apps/renderer/package.json

RUN pnpm install --frozen-lockfile --filter @lecture/renderer...

COPY packages/design-system ./packages/design-system
COPY packages/subject-packs ./packages/subject-packs
COPY apps/renderer ./apps/renderer

WORKDIR /workspace/apps/renderer
EXPOSE 4000
CMD ["pnpm", "start"]
