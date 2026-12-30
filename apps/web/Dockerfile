FROM node:22-alpine AS base
RUN corepack enable && corepack prepare pnpm@10.0.0 --activate

WORKDIR /workspace

COPY pnpm-workspace.yaml pnpm-lock.yaml package.json tsconfig.base.json ./
COPY packages/design-system/package.json ./packages/design-system/package.json
COPY packages/subject-packs/package.json ./packages/subject-packs/package.json
COPY apps/web/package.json ./apps/web/package.json

RUN pnpm install --frozen-lockfile --filter @lecture/web...

COPY packages/design-system ./packages/design-system
COPY packages/subject-packs ./packages/subject-packs
COPY apps/web ./apps/web

ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL

RUN pnpm --filter @lecture/web build

WORKDIR /workspace/apps/web
EXPOSE 3000
CMD ["pnpm", "start"]
