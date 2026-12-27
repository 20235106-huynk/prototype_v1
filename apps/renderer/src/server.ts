import { randomUUID, timingSafeEqual } from "node:crypto";
import { createReadStream } from "node:fs";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import express, { type Request } from "express";
import { rateLimit } from "express-rate-limit";
import { bundle } from "@remotion/bundler";
import {
  type ChromiumOptions,
  makeCancelSignal,
  renderMedia,
  selectComposition,
} from "@remotion/renderer";
import {
  DEFAULT_RENDER_OPTIONS,
  type RenderOptions,
  type SlideDeckSpec,
} from "@lecture/design-system";

const app = express();
// Chặn gọi dồn dập, tính theo IP. API và worker chỉ có vài IP, nên để mức cao hơn hẳn nhu cầu thật:
// lệnh dựng bị 429 thì video thành ảnh tĩnh, lệnh hủy bị 429 thì giáo viên có thể mất credit.
app.use(
  rateLimit({ windowMs: 60_000, limit: 600, standardHeaders: "draft-8", legacyHeaders: false })
);
app.use(express.json({ limit: "25mb" }));

const PORT = Number(process.env.PORT || 4000);
const API_TOKEN = (process.env.REMOTION_API_TOKEN || "").trim();
if (!API_TOKEN) {
  console.error("Thiếu REMOTION_API_TOKEN: đặt cùng giá trị với API và worker (xem .env.example).");
  process.exit(1);
}
const EXPECTED_AUTHORIZATION = Buffer.from(`Bearer ${API_TOKEN}`);

// Giới hạn RAM cho mỗi video (spec/07, mục 4). Remotion báo lỗi nếu số tab nhiều hơn số nhân CPU.
const TABS_PER_RENDER = Math.min(2, os.availableParallelism());
// Chỉ có tác dụng với thẻ <Video>, <Audio> của @remotion/media; mặc định là nửa RAM còn trống.
const MEDIA_CACHE_BYTES = 256 * 1024 * 1024;
// Remotion tự thêm --no-zygote. /dev/shm được nới bằng shm_size trong docker-compose.
const CHROMIUM_OPTIONS: ChromiumOptions = { disableWebSecurity: true, gl: "swiftshader" };
const MAX_CONCURRENT_RENDERS = Math.max(
  1,
  Number(process.env.REMOTION_MAX_CONCURRENCY || 1)
);

let activeRenders = 0;
const waitQueue: Array<() => void> = [];

/** Video đang chờ hoặc đang dựng, theo render_id (ID lần chạy bên API). */
interface Render {
  waiting: boolean;
  controller: AbortController;
}
const renders = new Map<string, Render>();

/** Chờ tới lượt. Bị hủy khi còn chờ thì rời hàng và ném lỗi. */
async function acquireRenderSlot(signal: AbortSignal): Promise<void> {
  signal.throwIfAborted();
  if (activeRenders >= MAX_CONCURRENT_RENDERS) {
    await new Promise<void>((resolve, reject) => {
      waitQueue.push(resolve);
      signal.addEventListener("abort", () => {
        const index = waitQueue.indexOf(resolve);
        if (index === -1) return;
        waitQueue.splice(index, 1);
        reject(signal.reason);
      });
    });
  }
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

function isAuthorized(req: Request): boolean {
  const received = Buffer.from(req.headers.authorization ?? "");
  // timingSafeEqual ném lỗi khi hai chuỗi khác độ dài nên phải so độ dài trước.
  return (
    received.length === EXPECTED_AUTHORIZATION.length &&
    timingSafeEqual(received, EXPECTED_AUTHORIZATION)
  );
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

/** Giáo viên bấm Dừng. was_waiting: video còn xếp hàng, chưa tốn CPU, nên API hoàn tiền. */
app.delete("/renders/:id", (req, res) => {
  if (!isAuthorized(req)) {
    res.status(401).json({ error: "Unauthorized" });
    return;
  }
  const render = renders.get(req.params.id);
  if (!render) {
    res.status(404).json({ error: "Render not found" });
    return;
  }
  const wasWaiting = render.waiting;
  render.controller.abort();
  res.json({ was_waiting: wasWaiting });
});

app.post("/render-video", async (req, res) => {
  if (!isAuthorized(req)) {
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

  const renderId = String(req.body?.render_id ?? randomUUID());
  const controller = new AbortController();
  const { signal } = controller;
  const { cancelSignal, cancel } = makeCancelSignal();
  signal.addEventListener("abort", cancel);
  // Worker ngắt kết nối (bị dừng, quá giờ) thì không ai nhận video nữa.
  res.on("close", () => {
    if (!res.writableFinished) controller.abort();
  });

  const render: Render = { waiting: true, controller };
  renders.set(renderId, render);
  try {
    await acquireRenderSlot(signal);
  } catch {
    if (renders.get(renderId) === render) renders.delete(renderId);
    if (!res.destroyed) res.status(409).json({ error: "Render cancelled" });
    return;
  }
  render.waiting = false;
  let tmpDir: string | undefined;

  try {
    tmpDir = await fs.mkdtemp(path.join(os.tmpdir(), "remotion-lecture-"));
    const outPath = path.join(tmpDir, "lecture.mp4");
    const serveUrl = await getBundleLocation();
    const inputProps = { deck, options };
    const composition = await selectComposition({
      serveUrl,
      id: "LectureVideo",
      inputProps,
      chromiumOptions: CHROMIUM_OPTIONS,
    });
    signal.throwIfAborted();

    await renderMedia({
      composition,
      serveUrl,
      codec: "h264",
      outputLocation: outPath,
      inputProps,
      cancelSignal,
      concurrency: TABS_PER_RENDER,
      mediaCacheSizeInBytes: MEDIA_CACHE_BYTES,
      chromiumOptions: CHROMIUM_OPTIONS,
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
    if (signal.aborted) console.log(`Render ${renderId} cancelled`);
    else console.error("Remotion render error:", err);
    if (!res.headersSent && !res.destroyed) {
      res.status(500).json({ error: err instanceof Error ? err.message : "Render failed" });
    }
  } finally {
    // Lần chạy được ARQ chạy lại dùng cùng ID, nên chỉ xóa đúng lượt này.
    if (renders.get(renderId) === render) renders.delete(renderId);
    releaseRenderSlot();
    if (tmpDir) await fs.rm(tmpDir, { recursive: true, force: true }).catch(() => {});
  }
});

app.listen(PORT, "0.0.0.0", () => {
  console.log(
    `Remotion renderer service listening on :${PORT} (max_concurrency=${MAX_CONCURRENT_RENDERS})`
  );
});
