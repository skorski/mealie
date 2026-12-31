// `pnpm lint:complexity`: lints only the new-code paths, where eslint.config.mjs applies the strict
// complexity block. `pnpm lint` enforces the same rules; this is the fast, focused check.
import { ESLint } from "eslint";
import { NEW_CODE_PATHS } from "./new-code-paths.mjs";

const eslint = new ESLint({ errorOnUnmatchedPattern: false });
const results = await eslint.lintFiles(NEW_CODE_PATHS);
const formatter = await eslint.loadFormatter("stylish");
const output = await formatter.format(results);

const problems = results.reduce((sum, r) => sum + r.errorCount + r.warningCount, 0);
if (problems > 0) {
  console.error(output);
  process.exitCode = 1;
}
else {
  console.log(`lint:complexity: ${results.length} new-code file(s) passed.`);
}
