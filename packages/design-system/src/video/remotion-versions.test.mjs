// Kiểm tra mọi gói Remotion trong monorepo dùng cùng một phiên bản và chỉ có một bản remotion.
import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const REPO_ROOT = new URL("../../../../", import.meta.url);
const EXACT_SEMVER = /^\d+\.\d+\.\d+$/;

function readJson(relativePath) {
  return JSON.parse(fs.readFileSync(new URL(relativePath, REPO_ROOT), "utf8"));
}

function readText(relativePath) {
  return fs.readFileSync(new URL(relativePath, REPO_ROOT), "utf8");
}

function collectRemotionDeps(pkg, label) {
  const found = [];
  for (const field of ["dependencies", "devDependencies", "peerDependencies"]) {
    const table = pkg[field] ?? {};
    for (const [name, version] of Object.entries(table)) {
      if (name === "remotion" || name.startsWith("@remotion/")) {
        found.push({ label, field, name, version });
      }
    }
  }
  return found;
}

/** Tách nội dung một mục cấp 0 trong pnpm-lock.yaml (importers, packages, snapshots). */
function lockfileSection(lockText, sectionName) {
  const lines = lockText.split(/\r?\n/);
  const start = lines.findIndex((line) => line === `${sectionName}:`);
  assert.notEqual(start, -1, `Không tìm thấy mục ${sectionName}: trong pnpm-lock.yaml`);
  let end = lines.length;
  for (let i = start + 1; i < lines.length; i += 1) {
    if (/^[a-zA-Z0-9_-]+:/.test(lines[i])) {
      end = i;
      break;
    }
  }
  return lines.slice(start + 1, end);
}

/** Lấy phiên bản đã khóa của một gói trong từng importer của pnpm-lock.yaml. */
function importerDepVersion(importersLines, importerPath, pkgName) {
  const importerHeader = `  ${importerPath}:`;
  const start = importersLines.findIndex((line) => line === importerHeader);
  if (start === -1) return null;

  const pkgKeyPlain = `      ${pkgName}:`;
  const pkgKeyQuoted = `      '${pkgName}':`;
  for (let i = start + 1; i < importersLines.length; i += 1) {
    const line = importersLines[i];
    if (/^  \S/.test(line)) break; // sang importer khác
    if (line === pkgKeyPlain || line === pkgKeyQuoted) {
      for (let j = i + 1; j < importersLines.length; j += 1) {
        const sub = importersLines[j];
        if (!sub.startsWith("        ")) break;
        const match = sub.match(/^        version:\s*'?([^']+?)'?\s*$/);
        if (match) return match[1];
      }
    }
  }
  return null;
}

test("khai báo Remotion và design-system/video trong các package.json nhất quán và khóa cứng phiên bản", () => {
  const webPkg = readJson("apps/web/package.json");
  const rendererPkg = readJson("apps/renderer/package.json");
  const dsPkg = readJson("packages/design-system/package.json");

  // Web có remotion và @remotion/player.
  assert.ok(webPkg.dependencies?.remotion, "apps/web phải khai báo remotion trong dependencies");
  assert.ok(
    webPkg.dependencies?.["@remotion/player"],
    "apps/web phải khai báo @remotion/player trong dependencies"
  );

  // Renderer có đủ bộ remotion.
  assert.ok(rendererPkg.dependencies?.remotion, "apps/renderer phải khai báo remotion");
  assert.ok(
    rendererPkg.dependencies?.["@remotion/bundler"],
    "apps/renderer phải khai báo @remotion/bundler"
  );
  assert.ok(
    rendererPkg.dependencies?.["@remotion/renderer"],
    "apps/renderer phải khai báo @remotion/renderer"
  );

  // Design system khai báo remotion và katex ở peerDependencies (không ở dependencies) và export ./video.
  assert.equal(
    dsPkg.dependencies?.remotion,
    undefined,
    "packages/design-system không được đặt remotion trong dependencies"
  );
  assert.equal(
    dsPkg.dependencies?.katex,
    undefined,
    "packages/design-system không được đặt katex trong dependencies"
  );
  assert.ok(
    dsPkg.peerDependencies?.remotion,
    "packages/design-system phải khai báo remotion trong peerDependencies"
  );
  assert.ok(
    dsPkg.peerDependencies?.katex,
    "packages/design-system phải khai báo katex trong peerDependencies"
  );
  assert.equal(
    dsPkg.exports?.["./video"],
    "./src/video/index.ts",
    "packages/design-system phải export đường dẫn riêng ./video"
  );

  // Mọi gói Remotion ở cả 3 package.json phải khóa đúng cùng một phiên bản chính xác (không có ^ hoặc ~).
  const allRemotion = [
    ...collectRemotionDeps(webPkg, "apps/web"),
    ...collectRemotionDeps(rendererPkg, "apps/renderer"),
    ...collectRemotionDeps(dsPkg, "packages/design-system"),
  ];
  assert.ok(allRemotion.length >= 6);
  const versions = new Set();
  for (const dep of allRemotion) {
    assert.match(
      dep.version,
      EXACT_SEMVER,
      `${dep.label} (${dep.field}.${dep.name}) phải khóa cứng phiên bản, đang là "${dep.version}"`
    );
    versions.add(dep.version);
  }
  assert.equal(
    versions.size,
    1,
    `Mọi gói Remotion phải cùng phiên bản, tìm thấy: ${[...versions].join(", ")}`
  );
});

test("pnpm-lock.yaml khóa mọi gói Remotion về cùng một phiên bản và chỉ có một bản remotion", () => {
  const webPkg = readJson("apps/web/package.json");
  const expectedVersion = webPkg.dependencies?.remotion;
  assert.match(
    String(expectedVersion ?? ""),
    EXACT_SEMVER,
    "apps/web phải khóa cứng phiên bản remotion trước khi đối chiếu lockfile"
  );

  const lockText = readText("pnpm-lock.yaml");

  // 1. Mục packages: mọi gói remotion và @remotion/* phải có đúng một phiên bản.
  const packageLines = lockfileSection(lockText, "packages");
  const packageVersions = new Set();
  for (const line of packageLines) {
    const match = line.match(/^  '?(remotion|@remotion\/[^@']+)@([^':]+)'?:\s*$/);
    if (match) {
      packageVersions.add(match[2]);
    }
  }
  assert.deepEqual(
    [...packageVersions],
    [expectedVersion],
    `Mục packages trong pnpm-lock.yaml có nhiều phiên bản Remotion: ${[...packageVersions].join(", ")}`
  );

  // 2. Mục snapshots: chỉ được có đúng 1 bản remotion để React Context của Player không hỏng.
  const snapshotLines = lockfileSection(lockText, "snapshots");
  const remotionSnapshots = [];
  const snapshotVersions = new Set();
  for (const line of snapshotLines) {
    const match = line.match(/^  '?(remotion|@remotion\/[^@']+)@([^(':\s]+)(?:\([^']*\))?'?:\s*$/);
    if (match) {
      snapshotVersions.add(match[2]);
      if (match[1] === "remotion") {
        remotionSnapshots.push(line.trim().replace(/:$/, ""));
      }
    }
  }
  assert.deepEqual(
    [...snapshotVersions],
    [expectedVersion],
    `Mục snapshots trong pnpm-lock.yaml có nhiều phiên bản Remotion: ${[...snapshotVersions].join(", ")}`
  );
  assert.equal(
    remotionSnapshots.length,
    1,
    `Chỉ được có đúng 1 snapshot của gói remotion, tìm thấy ${remotionSnapshots.length}: ${remotionSnapshots.join(", ")}`
  );

  // 3. Mục importers: apps/web, apps/renderer và packages/design-system cùng dùng một phiên bản remotion.
  const importerLines = lockfileSection(lockText, "importers");
  const webRemotion = importerDepVersion(importerLines, "apps/web", "remotion");
  const webPlayer = importerDepVersion(importerLines, "apps/web", "@remotion/player");
  const rendererRemotion = importerDepVersion(importerLines, "apps/renderer", "remotion");
  const dsRemotion = importerDepVersion(importerLines, "packages/design-system", "remotion");

  assert.ok(webRemotion, "pnpm-lock.yaml thiếu remotion ở apps/web");
  assert.ok(webPlayer, "pnpm-lock.yaml thiếu @remotion/player ở apps/web");
  assert.ok(rendererRemotion, "pnpm-lock.yaml thiếu remotion ở apps/renderer");
  assert.ok(dsRemotion, "pnpm-lock.yaml thiếu remotion ở packages/design-system");
  assert.equal(
    webRemotion,
    rendererRemotion,
    `apps/web (${webRemotion}) và apps/renderer (${rendererRemotion}) dùng khác bản remotion`
  );
  assert.equal(
    dsRemotion,
    webRemotion,
    `packages/design-system (${dsRemotion}) và apps/web (${webRemotion}) dùng khác bản remotion`
  );
  assert.ok(
    webPlayer.startsWith(`${expectedVersion}(`) || webPlayer === expectedVersion,
    `@remotion/player ở apps/web (${webPlayer}) không khớp phiên bản ${expectedVersion}`
  );
});
