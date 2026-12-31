import { useLocalStorage, useNow } from "@vueuse/core";

/** Start now and see when it is ready, or pick when it must be ready. */
export type TimingMode = "now" | "ready-by";

/** A local "YYYY-MM-DDTHH:mm" string. */
export function localDateTime(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** The next quarter hour after a time. */
export function nextQuarterHour(d: Date): Date {
  const out = new Date(d);
  out.setSeconds(0, 0);
  out.setMinutes(Math.ceil((out.getMinutes() + 1) / 15) * 15);
  return out;
}

/**
 * When a bake starts and ends. It starts now by default. With a ready-by time, the rise can fit
 * the hours until then (which changes the yeast) or keep the recipe's times and start later.
 * Whether to fit is kept in this browser; the mode and time are not, so each visit starts now.
 */
export function useBakeTiming() {
  const mode = ref<TimingMode>("now");
  const fit = useLocalStorage<boolean>("bake-timing-fit", true);
  const readyBy = ref(localDateTime(nextQuarterHour(new Date(Date.now() + 24 * 3600 * 1000))));
  const now = useNow({ interval: 30_000 });
  /** Hours from now until the ready-by time. */
  const availableHours = computed(() => (new Date(readyBy.value).getTime() - now.value.getTime()) / 3_600_000);
  /** True when the rise should fit the time until ready-by. */
  const fitting = computed(() => mode.value === "ready-by" && fit.value);
  return { mode, fit, readyBy, now, availableHours, fitting };
}

export type BakeTiming = ReturnType<typeof useBakeTiming>;
