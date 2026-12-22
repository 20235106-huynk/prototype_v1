import { createReadStream } from "node:fs";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import express from "express";
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import {
  DEFAULT_RENDER_OPTIONS,
  type RenderOptions,
  type SlideDeckSpec,
} from "@lecture/design-system";

const app = express();
app.use(express.json({ limit: "25mb" }));

const PORT = Number(process.env.PORT || 4000);
const API_TOKEN = process.env.REMOTION_API_TOKEN || "";
const MAX_CONCURRENT_RENDERS = Math.max(
  1,
  Number(process.env.REMOTION_MAX_CONCURRENCY || 1)
);

let activeRenders = 0;
const waitQueue: Array<() => void> = [];

async function acquireRenderSlot(): Promise<void> {
  if (activeRenders < MAX_CONCURRENT_RENDERS) {
    activeRenders += 1;
    return;
  }
  await new Promise<void>((resolve) => waitQueue.push(resolve));
  activeRenders += 1;
}

function releaseRenderSlot(): void {
  activeRenders = Math.max(0, activeRenders - 1);
  const next = waitQueue.shift();
  if (next) next();
}

let bundleLocationPromise: Promise<string> | null = null;

function getBundleLocation(): Promise<string> {
  if (!bundleLocationPromise) {
    const entryPoint = path.resolve(process.cwd(), "src/Root.tsx");
    const promise = bundle({ entryPoint }).catch((err: unknown) => {
      bundleLocationPromise = null;
      throw err;
    });
    bundleLocationPromise = promise;
    return promise;
  }
  return bundleLocationPromise;
}

app.get("/health", (_req, res) => {
  res.json({
    status: "ok",
    engine: "remotion",
    active_renders: activeRenders,
    queued_renders: waitQueue.length,
    max_concurrency: MAX_CONCURRENT_RENDERS,
  });
});

app.post("/render-video", async (req, res) => {
  if (API_TOKEN && req.headers.authorization !== `Bearer ${API_TOKEN}`) {
    res.status(401).json({ error: "Unauthorized" });
    return;
  }

  const deck = req.body?.deck as SlideDeckSpec | undefined;
  const rawOptions = req.body?.options as Partial<RenderOptions> | undefined;

  if (!deck || !Array.isArray(deck.slides) || deck.slides.length === 0) {
    res.status(400).json({ error: "Invalid deck payload" });
    return;
  }

  const options: RenderOptions = {
    slide: { ...DEFAULT_RENDER_OPTIONS.slide, ...(rawOptions?.slide || {}) },
    video: { ...DEFAULT_RENDER_OPTIONS.video, ...(rawOptions?.video || {}) },
  };

  await acquireRenderSlot();
  const tmpDir = await fs.mkdtemp(path.join(os.tmpdir(), "remotion-lecture-"));
  const outPath = path.join(tmpDir, "lecture.mp4");

  try {
    const serveUrl = await getBundleLocation();
    const inputProps = { deck, options };
    const composition = await selectComposition({
      serveUrl,
      id: "LectureVideo",
      inputProps,
    });

    // TODO(PR-OPS-01): Đặt concurrency: 2, mediaCacheSizeInBytes 256 MB, gl "swiftshader" và args
    //   --disable-dev-shm-usage, --no-zygote để Chromium không hết RAM.
    await renderMedia({
      composition,
      serveUrl,
      codec: "h264",
      outputLocation: outPath,
      inputProps,
      chromiumOptions: {
        disableWebSecurity: true,
      },
    });

    const stat = await fs.stat(outPath);
    res.setHeader("Content-Type", "video/mp4");
    res.setHeader("Content-Length", String(stat.size));

    await new Promise<void>((resolve, reject) => {
      const stream = createReadStream(outPath);
      stream.on("error", reject);
      res.on("close", () => resolve());
      res.on("finish", () => resolve());
      stream.pipe(res);
    });
  } catch (err) {
    console.error("Remotion render error:", err);
    if (!res.headersSent) {
      res.status(500).json({ error: err instanceof Error ? err.message : "Render failed" });
    }
  } finally {
    releaseRenderSlot();
    await fs.rm(tmpDir, { recursive: true, force: true }).catch(() => {});
  }
});

app.listen(PORT, "0.0.0.0", () => {
  console.log(
    `Remotion renderer service listening on :${PORT} (max_concurrency=${MAX_CONCURRENT_RENDERS})`
  );
});
