// `pnpm lint:dead`: runs knip on the whole frontend, then fails only on issues (unused files,
// exports, types, enum/class members, unlisted or unresolved imports) in the new-code paths.
// Legacy findings are visible with `pnpm knip`.
import { spawnSync } from "node:child_process";
import path from "node:path";
import { NEW_CODE_PATHS } from "./new-code-paths.mjs";

const knip = spawnSync("pnpm", ["exec", "knip", "--reporter", "json", "--no-exit-code"], {
  encoding: "utf8",
  maxBuffer: 64 * 1024 * 1024,
});

let report;
try {
  report = JSON.parse(knip.stdout);
}
catch {
  console.error(knip.stdout, knip.stderr);
  console.error("lint:dead: knip did not produce a JSON report (has `pnpm nuxt prepare` run?)");
  process.exit(2);
}

const isNewCode = file => NEW_CODE_PATHS.some(glob => path.matchesGlob(file, glob));

const problems = [];
for (const issue of report.issues) {
  if (!isNewCode(issue.file)) {
    continue;
  }
  for (const [type, entries] of Object.entries(issue)) {
    if (!Array.isArray(entries)) {
      continue;
    }
    for (const entry of entries) {
      // `duplicates` entries are groups of names exported twice.
      const item = Array.isArray(entry) ? { name: entry.map(e => e.name).join(" = ") } : entry;
      const where = item.line ? `${issue.file}:${item.line}:${item.col}` : issue.file;
      problems.push(`${where}  knip/${type}${type === "files" ? "" : `  ${item.name}`}`);
    }
  }
}

if (knip.stderr.includes("ERROR")) {
  console.error(knip.stderr);
  console.error("lint:dead: knip reported configuration errors");
  process.exit(2);
}

if (problems.length > 0) {
  console.error(problems.join("\n"));
  console.error(`\n${problems.length} dead-code issue(s) in new code. Remove them, or use them.`);
  process.exitCode = 1;
}
else {
  console.log("lint:dead: no dead code in new-code paths.");
}
