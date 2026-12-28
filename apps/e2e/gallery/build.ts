/** Đóng gói render.tsx rồi nạp lên. Phải chạy từ thư mục apps/e2e. */
import { createRequire } from "node:module";
import { join } from "node:path";
import { build } from "esbuild";

type RenderSlide = (input: {
  slide: Record<string, unknown>;
  deck?: Record<string, unknown>;
  width?: number;
}) => string;

export async function loadRenderSlide(): Promise<RenderSlide> {
  const modules = join(process.cwd(), "node_modules");
  const outfile = join(process.cwd(), "results", `render-${process.pid}.cjs`);
  await build({
    entryPoints: ["gallery/render.tsx"],
    outfile,
    bundle: true,
    platform: "node",
    format: "cjs",
    jsx: "automatic",
    logLevel: "error",
    // design-system nằm ngoài thư mục này nên phải chỉ chỗ tìm react.
    nodePaths: [modules],
    alias: { react: join(modules, "react"), "react-dom": join(modules, "react-dom") },
    define: { "process.env.NODE_ENV": '"production"' },
  });
  return createRequire(join(process.cwd(), "package.json"))(outfile).renderSlide;
}
