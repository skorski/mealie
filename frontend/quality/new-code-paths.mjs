// Files written for the crusts-and-batches feature and later features. They get the strict complexity block in
// eslint.config.mjs and dead-code checks in `pnpm lint:dead`; legacy code keeps the default rules.
// Globs are relative to frontend/. `[[]groupSlug]` matches the literal `[groupSlug]` directory.
export const NEW_CODE_TS = [
  "app/lib/pizza/crusts*.ts",
  "app/lib/pizza/nudges*.ts",
  "app/lib/pizza/scatter*.ts",
  "app/lib/pizza/report*.ts",
  "app/lib/pizza/bake*.ts",
  "app/composables/use-crusts.ts",
  "app/composables/use-bakes.ts",
  "app/composables/use-dough-batches.ts",
  "app/composables/use-dough-crust.ts",
  "app/lib/api/user/bakes.ts",
  "app/lib/api/user/batches.ts",
  "app/lib/baking/balance.ts",
  "app/composables/use-dough-balance.ts",
];

export const NEW_CODE_VUE = [
  "app/components/Domain/Pizza/PizzaCrust*.vue",
  "app/components/Domain/Pizza/PizzaBake*.vue",
  "app/components/Domain/Pizza/PizzaDough*.vue",
  "app/components/Domain/Pizza/PizzaReport*.vue",
  "app/pages/g/[[]groupSlug]/pizza/bakes.vue",
  "app/pages/g/[[]groupSlug]/pizza/report.vue",
  "app/components/Domain/Baking/BakingBalance*.vue",
];

export const NEW_CODE_PATHS = [...NEW_CODE_TS, ...NEW_CODE_VUE];
