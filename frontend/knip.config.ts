import type { KnipConfig } from "knip";

// `pnpm knip` reports unused files, exports, types and dependencies across the whole frontend
// (the Nuxt and Vitest plugins are enabled automatically and need `nuxt prepare` to have run).
// `pnpm lint:dead` runs the same analysis but only fails on issues in quality/new-code-paths.mjs.
const config: KnipConfig = {
  entry: [
    // Loaded by @nuxtjs/i18n from nuxt.config.ts
    "app/i18n.config.ts",
    "app/lang/locales/*.ts",
  ],
  ignore: [
    // Generated from the Pydantic schemas by `mise run dev:generate`
    "app/lib/api/types/**",
  ],
};

export default config;
