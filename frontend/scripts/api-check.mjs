/** `npm run api:check` — regenerate the client and fail if anything moved.
 *
 *  Git-independent on purpose: the check has to work in a dirty tree and on a fresh clone alike,
 *  so it snapshots the generated tree, regenerates over it, compares byte-for-byte, and puts the
 *  committed bytes back before exiting. A failure means the backend schema changed and the
 *  generated client in the repo is stale — run `npm run api:generate` and commit the result.
 */
import { cpSync, existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, relative, resolve } from "node:path";
import { spawnSync } from "node:child_process";

const root = resolve(import.meta.dirname, "..");
const generated = join(root, "src", "lib", "api", "generated");

function walk(dir) {
  const out = new Map();
  if (!existsSync(dir)) return out;
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) {
      for (const [k, v] of walk(full)) out.set(k, v);
    } else {
      out.set(relative(generated, full).split("\\").join("/"), readFileSync(full));
    }
  }
  return out;
}

const before = walk(generated);
const backup = mkdtempSync(join(tmpdir(), "orval-check-"));
if (existsSync(generated)) cpSync(generated, backup, { recursive: true });

// Invoked as a plain node script rather than through `npx`: no shell, so the command is
// identical on Windows and POSIX and nothing is string-concatenated into a shell.
const orvalBin = join(root, "node_modules", "orval", "dist", "bin", "orval.js");
const orval = spawnSync(process.execPath, [orvalBin, "--config", "orval.config.ts"], {
  cwd: root,
  stdio: "inherit",
});
if (orval.status !== 0) {
  rmSync(generated, { recursive: true, force: true });
  cpSync(backup, generated, { recursive: true });
  rmSync(backup, { recursive: true, force: true });
  console.error("api:check — orval failed to generate. Is the schema reachable?");
  process.exit(orval.status ?? 1);
}

const after = walk(generated);
const drift = [];
for (const [file, bytes] of after) {
  const previous = before.get(file);
  if (previous === undefined) drift.push(`+ ${file}`);
  else if (!previous.equals(bytes)) drift.push(`~ ${file}`);
}
for (const file of before.keys()) if (!after.has(file)) drift.push(`- ${file}`);

rmSync(generated, { recursive: true, force: true });
cpSync(backup, generated, { recursive: true });
rmSync(backup, { recursive: true, force: true });

if (drift.length > 0) {
  console.error("api:check — the committed client is stale. Drift:");
  for (const line of drift) console.error(`  ${line}`);
  console.error("Run `npm run api:generate` and commit src/lib/api/generated/.");
  process.exit(1);
}
console.log(`api:check — no drift (${after.size} generated files).`);
