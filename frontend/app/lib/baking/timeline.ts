// One bake timeline for the Baker and the Dough Calculator: the recipe's steps, with the fermentation
// steps timed by the yeast plan, worked back from a ready-by time. No Vue, no requests.
import { cToF, proofHoursOf, type FermentationPlan } from "./yeast";

export type TimelinePhase = "preferment" | "mix" | "bulk" | "cold" | "proof" | "bake" | "other";

/** The preferment build: a warm ferment, then optional fridge time. */
export interface PrefermentBuild {
  hours: number;
  tempF: number;
  coldHours: number;
  coldTempF: number;
}

export interface TimelineStep {
  key: string;
  /** The recipe's own title. Synthetic steps use `titleKey` instead. */
  title?: string;
  titleKey?: string;
  phase: TimelinePhase;
  hours: number;
  /** The first step of its phase. It carries the phase's settings. */
  lead: boolean;
  /** Air temperature the step names, in °F, if any. */
  tempF?: number | null;
  /** A preferment that is on hand, so nothing needs building. */
  skipped?: boolean;
}

export interface RecipeStepLike {
  summary?: string | null;
  text?: string | null;
  durationSeconds?: number | null;
}

const PREFERMENT_WORDS = /\b(sponge|poolish|biga|levain|preferment|pre-ferment|p[aâ]te ferment[eé]e|old dough|starter build|build the starter)\b/i;
const COLD_WORDS = /(refrigerat|fridge|cold (proof|ferment|retard|rise)|retard)/i;
const BULK_WORDS = /\b(bulk|first rise|ferment|rise)\b/i;
const PROOF_WORDS = /\b(proof|second rise|final rise)\b/i;
const MIX_WORDS = /\b(mix|combine|knead|incorporate|dough)\b/i;
const BAKE_WORDS = /\bbake\b/i;

/** Hours a preferment step needs before it counts as the build, not just mixing it. */
const MIN_BUILD_HOURS = 0.5;

function hoursOf(step: RecipeStepLike): number {
  return Math.max(0, (step.durationSeconds ?? 0) / 3600);
}

/** The phase a recipe step belongs to, from its title first and its text second. */
export function classifyStep(step: RecipeStepLike): TimelinePhase {
  const title = step.summary ?? "";
  const text = step.text ?? "";
  const both = `${title} ${text}`;
  const hours = hoursOf(step);
  if (PREFERMENT_WORDS.test(title) || (!title && PREFERMENT_WORDS.test(text))) {
    if (hours >= MIN_BUILD_HOURS && !/\b(add|incorporate)\b/i.test(title)) {
      return "preferment";
    }
    return "other";
  }
  if (BAKE_WORDS.test(title)) return "bake";
  if (PROOF_WORDS.test(title)) return COLD_WORDS.test(both) ? "cold" : "proof";
  if (BULK_WORDS.test(title)) return "bulk";
  if (COLD_WORDS.test(title)) return "cold";
  if (MIX_WORDS.test(title)) return "mix";
  if (!title) {
    if (COLD_WORDS.test(text) && hours >= 1) return "cold";
    if (PROOF_WORDS.test(text) && hours >= MIN_BUILD_HOURS) return "proof";
    if (/\b(rise|ferment)\b/i.test(text) && hours >= MIN_BUILD_HOURS) return "bulk";
  }
  return "other";
}

/** A short step that mixes the preferment, such as "Prepare Sponge". Not needed when it is on hand. */
function isPrefermentPrep(step: RecipeStepLike): boolean {
  const title = step.summary ?? "";
  return PREFERMENT_WORDS.test(title) && !/\b(add|incorporate)\b/i.test(title) && classifyStep(step) === "other";
}

/** The first temperature a text names, in °F. "27°C" gives 80.6. */
export function stepTempF(text: string | null | undefined): number | null {
  const m = /(-?\d+(?:[.,]\d+)?)\s*°\s*([CF])\b/i.exec(text ?? "");
  if (!m) return null;
  const n = Number.parseFloat(m[1]!.replace(",", "."));
  if (!Number.isFinite(n)) return null;
  return m[2]!.toUpperCase() === "C" ? cToF(n) : n;
}

/** Warm hours a preferment step names, such as "for 3 hours", when that is less than the whole step. */
function warmHours(text: string, total: number): number | null {
  const m = /(\d+(?:[.,]\d+)?)\s*(?:hours?|hrs?|h)\b/i.exec(text);
  if (!m) return null;
  const n = Number.parseFloat(m[1]!.replace(",", "."));
  return Number.isFinite(n) && n > 0 && n < total ? n : null;
}

/** A room temperature the plan can use: something between 55 and 95 °F. */
function roomTemp(tempF: number | null): number | null {
  return tempF !== null && tempF >= 55 && tempF <= 95 ? Math.round(tempF) : null;
}

/** A fridge temperature the plan can use: something between 33 and 50 °F. */
function fridgeTemp(tempF: number | null): number | null {
  return tempF !== null && tempF >= 33 && tempF <= 50 ? Math.round(tempF) : null;
}

export interface StepTiming {
  plan: FermentationPlan;
  preferment: PrefermentBuild | null;
  /** True when the recipe's steps had room-temperature rise times to read. */
  found: boolean;
}

/**
 * The yeast plan and preferment build the recipe's own steps describe. Steps without times fall back
 * to the defaults. A preferment step like "3 hours at 27°C, then refrigerate" splits into warm and fridge time.
 */
export function timingFromSteps(
  steps: RecipeStepLike[],
  fallback: FermentationPlan,
  prefermentFallback: { hours: number; tempF: number } | null,
): StepTiming {
  let bulk = 0;
  let proof = 0;
  let cold = 0;
  let room: number | null = null;
  let proofTemp: number | null = null;
  let fridge: number | null = null;
  let pre: PrefermentBuild | null = null;

  for (const step of steps) {
    const hours = hoursOf(step);
    const temp = stepTempF(step.text);
    switch (classifyStep(step)) {
      case "bulk":
        bulk += hours;
        room ??= roomTemp(temp);
        break;
      case "proof":
        proof += hours;
        proofTemp ??= roomTemp(temp);
        break;
      case "cold":
        cold += hours;
        fridge ??= fridgeTemp(temp);
        break;
      case "preferment": {
        const text = step.text ?? "";
        const chilled = COLD_WORDS.test(text);
        const warm = chilled ? warmHours(text, hours) : null;
        const next: PrefermentBuild = {
          hours: warm ?? (chilled ? 0 : hours),
          tempF: roomTemp(temp) ?? prefermentFallback?.tempF ?? fallback.roomTempF,
          coldHours: chilled ? hours - (warm ?? 0) : 0,
          coldTempF: fridgeTemp(temp) ?? fallback.coldTempF,
        };
        const prior = pre as PrefermentBuild | null;
        pre = prior
          ? { ...prior, hours: prior.hours + next.hours, coldHours: prior.coldHours + next.coldHours }
          : next;
        break;
      }
    }
  }

  const found = bulk + proof > 0;
  const plan: FermentationPlan = found
    ? {
        ...fallback,
        roomHours: round(bulk + proof),
        proofHours: round(proof),
        coldHours: round(cold),
        roomTempF: room ?? proofTemp ?? fallback.roomTempF,
        coldTempF: fridge ?? fallback.coldTempF,
      }
    : { ...fallback };
  const preferment = pre ?? (prefermentFallback ? { ...prefermentFallback, coldHours: 0, coldTempF: fallback.coldTempF } : null);
  return { plan, preferment: preferment && { ...preferment, hours: round(preferment.hours), coldHours: round(preferment.coldHours) }, found };
}

function round(hours: number): number {
  return Math.round(hours * 100) / 100;
}

/** Spread `total` over durations in their current proportions, or evenly when they are all 0. */
function spread(durations: number[], total: number): number[] {
  const sum = durations.reduce((s, d) => s + d, 0);
  return durations.map(d => (sum > 0 ? (total * d) / sum : total / durations.length));
}

export interface BreadTimelineInput {
  steps: RecipeStepLike[];
  plan: FermentationPlan;
  preferment: PrefermentBuild | null;
  /** True when the plan times the fermentation. False keeps the recipe's own step times. */
  timed: boolean;
  /** The preferment is on hand, so its build is skipped. */
  prefermentReady: boolean;
  /** Show a preferment step even when the recipe has no build step, such as for a levain on hand. */
  hasPreferment: boolean;
}

/** The recipe's steps with their phases, and the fermentation steps timed by the plan. */
export function breadTimeline(input: BreadTimelineInput): TimelineStep[] {
  const { plan, preferment, timed } = input;
  const steps: TimelineStep[] = input.steps.map((s, i) => ({
    key: `step-${i}`,
    title: s.summary || shortTitle(s.text),
    phase: classifyStep(s),
    hours: hoursOf(s),
    lead: false,
    tempF: stepTempF(s.text),
  }));

  // One step mixes the final dough: the first mix step after the preferment, else the first other step.
  if (!steps.some(s => s.phase === "mix")) {
    const first = steps.find(s => s.phase === "other");
    if (first) first.phase = "mix";
  }

  if (input.hasPreferment && !steps.some(s => s.phase === "preferment")) {
    steps.unshift({ key: "preferment", titleKey: "baking.timeline.build-preferment", phase: "preferment", hours: 0, lead: false });
  }

  if (timed) {
    const proof = proofHoursOf(plan);
    const cold = Math.max(0, plan.coldHours);
    const bulk = Math.max(0, plan.roomHours - proof);
    ensurePhase(steps, "bulk", bulk, "baking.timeline.bulk", after(steps, ["mix"]));
    ensurePhase(steps, "cold", cold, "baking.timeline.cold", after(steps, ["bulk", "mix"]));
    ensurePhase(steps, "proof", proof, "baking.timeline.proof", before(steps, "bake"));
    retime(steps, "bulk", bulk);
    retime(steps, "cold", cold);
    retime(steps, "proof", proof);
    if (preferment) {
      retime(steps, "preferment", preferment.hours + preferment.coldHours);
    }
  }
  if (input.prefermentReady) {
    input.steps.forEach((source, i) => {
      const s = steps.find(x => x.key === `step-${i}`);
      if (s && (s.phase === "preferment" || isPrefermentPrep(source))) {
        s.hours = 0;
        s.skipped = true;
      }
    });
    for (const s of steps.filter(s => s.phase === "preferment")) {
      s.hours = 0;
      s.skipped = true;
    }
  }

  const seen = new Set<TimelinePhase>();
  for (const s of steps) {
    s.lead = !seen.has(s.phase) && s.phase !== "other";
    seen.add(s.phase);
  }
  return steps;
}

function after(steps: TimelineStep[], phases: TimelinePhase[]): number {
  for (const phase of phases) {
    const last = steps.map(s => s.phase).lastIndexOf(phase);
    if (last >= 0) return last + 1;
  }
  return Math.min(1, steps.length);
}

function before(steps: TimelineStep[], phase: TimelinePhase): number {
  const i = steps.findIndex(s => s.phase === phase);
  return i >= 0 ? i : steps.length;
}

/** Adds a step for a phase the plan times but the recipe has no step for. */
function ensurePhase(steps: TimelineStep[], phase: TimelinePhase, hours: number, titleKey: string, at: number) {
  if (hours > 0 && !steps.some(s => s.phase === phase)) {
    steps.splice(at, 0, { key: `added-${phase}`, titleKey, phase, hours, lead: false });
  }
}

function retime(steps: TimelineStep[], phase: TimelinePhase, total: number) {
  const group = steps.filter(s => s.phase === phase);
  if (!group.length) return;
  spread(group.map(s => s.hours), Math.max(0, total)).forEach((h, i) => (group[i]!.hours = h));
}

/** A short title from a step's text: its first sentence, at most 70 characters. */
export function shortTitle(text: string | null | undefined): string {
  const plain = (text ?? "").replace(/[#*_`>[\]()]/g, "").trim();
  const sentence = plain.split(/(?<=[.!?])\s/)[0] ?? plain;
  return sentence.length > 70 ? `${sentence.slice(0, 67)}...` : sentence;
}

export interface PizzaTimelineInput {
  plan: FermentationPlan;
  preferment: PrefermentBuild | null;
  prefermentReady: boolean;
  /** Show the preferment step, to choose one, even without a build. */
  showPreferment: boolean;
}

/** The Dough Calculator's timeline: preferment, mix, bulk, fridge, proof, then bake at the ready-by time. */
export function pizzaTimeline(input: PizzaTimelineInput): TimelineStep[] {
  const { plan, preferment } = input;
  const proof = proofHoursOf(plan);
  const cold = Math.max(0, plan.coldHours);
  const bulk = Math.max(0, plan.roomHours - proof);
  const steps: TimelineStep[] = [];
  if (input.showPreferment || preferment) {
    const build = preferment && !input.prefermentReady ? preferment.hours + preferment.coldHours : 0;
    steps.push({
      key: "preferment",
      titleKey: preferment ? "baking.timeline.build-preferment" : "baking.preferment",
      phase: "preferment",
      hours: build,
      lead: true,
      skipped: !!preferment && input.prefermentReady,
    });
  }
  steps.push({ key: "mix", titleKey: "pizza.dough-calc.step.mix", phase: "mix", hours: 0, lead: true });
  steps.push({ key: "bulk", titleKey: "pizza.dough-calc.step.bulk", phase: "bulk", hours: bulk, lead: true });
  if (cold > 0) {
    steps.push({ key: "ball-cold", titleKey: "pizza.dough-calc.step.ball-cold", phase: "other", hours: 0, lead: false });
    steps.push({ key: "cold", titleKey: "pizza.dough-calc.step.cold", phase: "cold", hours: cold, lead: true });
    steps.push({ key: "warm", titleKey: "pizza.dough-calc.step.warm", phase: "proof", hours: proof, lead: true });
  }
  else {
    steps.push({ key: "ball", titleKey: "pizza.dough-calc.step.ball", phase: "proof", hours: proof, lead: true });
  }
  steps.push({ key: "bake", titleKey: "pizza.dough-calc.step.bake", phase: "bake", hours: 0, lead: true });
  return steps;
}

/** Start times for the steps, worked back from the ready-by time. */
export function timelineStarts(steps: Pick<TimelineStep, "hours">[], readyBy: Date): Date[] {
  const starts: Date[] = [];
  let cursor = readyBy.getTime();
  for (let i = steps.length - 1; i >= 0; i--) {
    cursor -= Math.max(0, steps[i]!.hours) * 3600 * 1000;
    starts[i] = new Date(cursor);
  }
  return starts;
}

/** Plan changes for a new length of one phase. The room hours stay bulk plus proof. */
export function setPhaseHours(plan: FermentationPlan, phase: "bulk" | "proof" | "cold", hours: number): FermentationPlan {
  const h = Math.max(0, Number.isFinite(hours) ? hours : 0);
  const proof = proofHoursOf(plan);
  const bulk = Math.max(0, plan.roomHours - proof);
  if (phase === "cold") return { ...plan, coldHours: h };
  if (phase === "bulk") return { ...plan, roomHours: h + proof, proofHours: proof };
  return { ...plan, roomHours: bulk + h, proofHours: h };
}

/** The phase lengths a plan stands for. */
export function phaseHours(plan: FermentationPlan): { bulk: number; cold: number; proof: number } {
  const proof = proofHoursOf(plan);
  return { bulk: Math.max(0, plan.roomHours - proof), cold: Math.max(0, plan.coldHours), proof };
}
