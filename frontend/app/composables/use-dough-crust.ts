import { useCrusts } from "~/composables/use-crusts";
import type { useDoughCalculator } from "~/composables/use-dough-calculator";
import {
  fieldOfParam,
  fieldParam,
  hoursFromPlan,
  moveProcess,
  paramValues,
  planFields,
  processFromHours,
  rangeHint,
  type CalculatorField,
  type RangeHint,
} from "~/lib/pizza/crusts";
import { leversFor, type Goal, type Lever } from "~/lib/pizza/nudges";

type Calculator = ReturnType<typeof useDoughCalculator>;

/** The calculator state each field writes to. */
const STATE_FIELD: Record<CalculatorField, "hydrationPct" | "saltPct" | "oilPct" | "sugarPct" | "yeastPctOverride" | "gPerSqIn"> = {
  hydration: "hydrationPct",
  salt: "saltPct",
  fat: "oilPct",
  sugar: "sugarPct",
  yeast: "yeastPctOverride",
  thickness: "gPerSqIn",
};

function finite(value: unknown): number {
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
}

/** The chosen crust in the Dough Calculator: its ranges for each field and the "Make it…" levers. */
export function useDoughCrust(c: Calculator) {
  const { crustBySlug, familyOf } = useCrusts();
  const s = c.state;

  const crust = computed(() => crustBySlug(s.value.crustSlug));
  const family = computed(() => familyOf(crust.value));
  const hours = computed(() => hoursFromPlan(c.plan.value, finite(s.value.cureHours)));
  /** The crust's process settings as they stand now, after any changes to the timeline. */
  const process = computed(() => processFromHours(crust.value?.process ?? {}, hours.value));

  const values = computed(() =>
    paramValues(family.value, {
      hydrationPct: finite(s.value.hydrationPct),
      saltPct: finite(s.value.saltPct),
      oilPct: finite(s.value.oilPct),
      sugarPct: finite(s.value.sugarPct),
      yeastPct: s.value.yeastType === "instant" ? finite(c.yeastPct.value) : null,
      gPerSqIn: c.thickness.value,
      bakeTempF: s.value.bakeTempF ?? null,
      bakeMinutes: s.value.bakeMinutes ?? null,
      process: process.value,
    }),
  );

  /** The quiet range line under a field, when the crust's family has a range for it. */
  function hint(field: CalculatorField): RangeHint | null {
    const param = crust.value ? fieldParam(family.value, field) : null;
    const value = param ? values.value[param.key] : undefined;
    return param && value !== undefined ? rangeHint(param.key, value, param.range) : null;
  }

  function levers(goal: Goal): Lever[] {
    return leversFor(goal, { values: values.value, family: family.value, crust: crust.value });
  }

  function applyLever(lever: Pick<Lever, "param" | "from" | "to">) {
    const field = fieldOfParam(lever.param);
    if (field) {
      Object.assign(s.value, { [STATE_FIELD[field]]: lever.to }, field === "thickness" ? { sizeMode: "size" } : {});
    }
    else if (lever.param === "bake_temp_f") {
      s.value.bakeTempF = lever.to;
    }
    else if (lever.param === "bake_minutes") {
      s.value.bakeMinutes = lever.to;
    }
    else {
      Object.assign(s.value, planFields(moveProcess(hours.value, lever.param, lever.to - lever.from)));
    }
  }

  /** Applies levers one after another, each from the values the one before left. */
  function apply(chosen: Lever[]) {
    chosen.forEach(applyLever);
  }

  /** Sets one crust setting, such as the cure hours or the oven, to a value. */
  function setParam(param: string, to: number) {
    applyLever({ param, from: values.value[param] ?? 0, to });
  }

  /** The settings shown beside the crust: its process steps and the bake. */
  const summaryKeys = computed(() => (crust.value ? [...Object.keys(crust.value.process), "bake_temp_f", "bake_minutes"] : []));

  /** The rise and bake as they stand, for a saved batch. */
  const batchProcess = computed<Record<string, number>>(() => {
    const p = c.effectivePlan.value;
    const h = hoursFromPlan(p, finite(s.value.cureHours));
    const bake: Record<string, number> = crust.value ? { bake_temp_f: finite(s.value.bakeTempF), bake_minutes: finite(s.value.bakeMinutes) } : {};
    return {
      ...process.value,
      bulk_hours: h.bulk,
      cold_hours: h.cold,
      cure_hours: h.cure,
      proof_hours: h.proof,
      room_temp_f: p.roomTempF,
      cold_temp_f: p.coldTempF,
      ...bake,
    };
  });

  return { crust, family, values, summaryKeys, batchProcess, hint, levers, apply, setParam };
}
