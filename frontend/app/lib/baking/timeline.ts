// One bake timeline for the Baker and the Dough Calculator: the recipe's steps, with the fermentation
// steps timed by the yeast plan, worked back from a ready-by time. No Vue, no requests.
import { keywordsOf, mentions } from "~/lib/recipe/modernist";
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
  /** The recipe step's text, for the Modernist layout and for finding its ingredients. */
  text?: string;
  /** Ingredient reference ids the recipe links to this step. */
  references?: string[];
  /** Oven temperature for a bake step. */
  oven?: OvenTemp | null;
}

/** An oven temperature or range, in °F, and the rest of the note, such as "8–12 min". */
export interface OvenTemp {
  lowF: number;
  highF: number;
  note?: string;
}

export interface RecipeStepLike {
  summary?: string | null;
  text?: string | null;
  durationSeconds?: number | null;
  ingredientReferences?: { referenceId?: string | null }[] | null;
}

/** The oven temperature a text names: "190°C (375°F)", "260–290°C, 8–12 min". Null without one. */
export function ovenTemp(text: string | null | undefined): OvenTemp | null {
  const m = /(\d+(?:[.,]\d+)?)(?:\s*[–-]\s*(\d+(?:[.,]\d+)?))?\s*°\s*([CF])\b/i.exec(text ?? "");
  if (!m) return null;
  const toF = (v: string) => {
    const n = Number.parseFloat(v.replace(",", "."));
    return m[3]!.toUpperCase() === "C" ? cToF(n) : n;
  };
  const lowF = toF(m[1]!);
  const highF = m[2] ? toF(m[2]) : lowF;
  // Under 250 °F is a dough or proofing temperature, not an oven.
  if (highF < 250) return null;
  const minutes = /(\d+(?:\s*[–-]\s*\d+)?\s*(?:min(?:utes)?|s|sec(?:onds)?)\b)/i.exec((text ?? "").slice(m.index + m[0].length));
  return { lowF, highF, note: minutes?.[1]?.replace(/\s+/g, " ") };
}

const PREFERMENT_WORDS = /\b(sponge|poolish|biga|levain|preferment|pre-ferment|p[aâ]te ferment[eé]e|old dough|starter build|build the starter)\b/i;
const COLD_WORDS = /(refrigerat|fridge|cold (proof|ferment|retard|rise)|retard)/i;
const BULK_WORDS = /\b(bulk|first rise|ferment|rise)\b/i;
const PROOF_WORDS = /\b(proof|second rise|final rise)\b/i;
const MIX_WORDS = /\b(mix|combine|knead|incorporate|dough)\b/i;
const BAKE_WORDS = /\bbake\b/i;
/** Drying a rolled crust: a cure goes in the fridge, an air-dry sits out on the counter. */
const CURE_WORDS = /\bcure\b/i;
const AIR_DRY_WORDS = /\bair[- ]dry\b/i;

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
  if (CURE_WORDS.test(title)) return "cold";
  if (AIR_DRY_WORDS.test(title)) return "proof";
  if (PROOF_WORDS.test(title)) return COLD_WORDS.test(both) ? "cold" : "proof";
  if (COLD_WORDS.test(title)) return "cold";
  if (BULK_WORDS.test(title)) return "bulk";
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
  const steps: TimelineStep[] = input.steps.map((s, i) => {
    const phase = classifyStep(s);
    return {
      key: `step-${i}`,
      title: s.summary || shortTitle(s.text),
      phase,
      hours: hoursOf(s),
      lead: false,
      tempF: phase === "bake" ? null : stepTempF(s.text),
      text: s.text ?? "",
      references: (s.ingredientReferences ?? []).map(r => r.referenceId ?? "").filter(Boolean),
      oven: phase === "bake" ? ovenTemp(s.text) : null,
    };
  });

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
  /** The style's bake note, such as "260–290°C, 8–12 min". */
  bakeNote?: string | null;
  plan: FermentationPlan;
  preferment: PrefermentBuild | null;
  prefermentReady: boolean;
  /** Show the preferment step, to choose one, even without a build. */
  showPreferment: boolean;
  /** Hours of the fridge time that a rolled crust cures uncovered, after the cold ferment. */
  cureHours?: number | null;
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
    const cure = Math.min(cold, Math.max(0, input.cureHours ?? 0));
    steps.push({ key: "ball-cold", titleKey: "pizza.dough-calc.step.ball-cold", phase: "other", hours: 0, lead: false });
    steps.push({ key: "cold", titleKey: "pizza.dough-calc.step.cold", phase: "cold", hours: cold - cure, lead: true });
    if (cure > 0) {
      steps.push({ key: "cure", titleKey: "pizza.dough-calc.step.cure", phase: "cold", hours: cure, lead: false });
    }
    steps.push({ key: "warm", titleKey: "pizza.dough-calc.step.warm", phase: "proof", hours: proof, lead: true });
  }
  else {
    steps.push({ key: "ball", titleKey: "pizza.dough-calc.step.ball", phase: "proof", hours: proof, lead: true });
  }
  steps.push({ key: "bake", titleKey: "pizza.dough-calc.step.bake", phase: "bake", hours: 0, lead: true, oven: ovenTemp(input.bakeNote) });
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

/** Each step's start, from a start time forward. */
export function timelineFrom(steps: Pick<TimelineStep, "hours">[], start: Date): Date[] {
  let cursor = start.getTime();
  return steps.map((s) => {
    const at = new Date(cursor);
    cursor += Math.max(0, s.hours) * 3600 * 1000;
    return at;
  });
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

/** Hours of the steps that do not rise: mixing, shaping, baking, and a preferment build. */
export function fixedHours(steps: TimelineStep[]): number {
  return steps.filter(s => !["bulk", "cold", "proof"].includes(s.phase)).reduce((t, s) => t + Math.max(0, s.hours), 0);
}

export interface FitResult {
  plan: FermentationPlan;
  /** False when even the shortest rise does not fit. */
  possible: boolean;
  /** The shortest time the whole bake can take, in hours. */
  minHours: number;
  availableHours: number;
}

/** A room rise longer than this goes partly into the fridge. */
const MAX_ROOM_HOURS = 8;
/** Fridge time shorter than this is not worth it. */
const MIN_COLD_HOURS = 2;

/**
 * Fits the rise into the hours there are. With less time, the fridge time goes first, then the
 * bulk rise and proof shrink together (to 1 hour and 30 minutes at least). With more time, the
 * fridge time grows; without a fridge, the room rise grows up to 8 hours and the rest goes in
 * the fridge. The yeast then follows the new plan.
 */
export function fitPlan(plan: FermentationPlan, fixed: number, availableHours: number): FitResult {
  const { bulk, cold, proof } = phaseHours(plan);
  const room = bulk + proof;
  const minBulk = Math.min(bulk, 1);
  const minProof = Math.min(proof, 0.5);
  const minHours = fixed + minBulk + minProof;
  const target = availableHours - fixed;
  const base = { plan, possible: false, minHours, availableHours };
  if (target < minBulk + minProof || target <= 0) {
    return base;
  }

  const scaled = (roomTarget: number, coldTarget: number): FermentationPlan => {
    if (room <= 0) {
      return { ...plan, roomHours: roomTarget, proofHours: 0, coldHours: coldTarget };
    }
    let b = (bulk * roomTarget) / room;
    let p = (proof * roomTarget) / room;
    if (b < minBulk || p < minProof) {
      p = Math.max(minProof, Math.min(p, roomTarget - minBulk));
      b = roomTarget - p;
    }
    return { ...plan, roomHours: round(b + p), proofHours: round(p), coldHours: round(coldTarget) };
  };

  let next: FermentationPlan;
  if (target <= room) {
    next = scaled(target, 0);
  }
  else if (target < room + cold) {
    const left = target - room;
    next = left >= MIN_COLD_HOURS ? scaled(room, left) : scaled(target, 0);
  }
  else if (cold > 0) {
    next = scaled(room, target - room);
  }
  else {
    const cap = Math.max(room, MAX_ROOM_HOURS);
    const left = target - Math.min(target, cap);
    next = left >= MIN_COLD_HOURS ? scaled(cap, left) : scaled(target, 0);
  }
  return { plan: next, possible: true, minHours, availableHours };
}

export interface BakeFit extends FitResult {
  /** The preferment build, with its fridge time cut when the time is short. */
  preferment: PrefermentBuild | null;
}

/**
 * Fits a whole bake into the hours there are. Like `fitPlan`, and when the time is short even with
 * no fridge time for the dough, the preferment's fridge time is cut before the room rises shrink.
 * `fixed` includes the preferment's build; `preferment` is null when nothing is built.
 */
export function fitBake(plan: FermentationPlan, preferment: PrefermentBuild | null, fixed: number, availableHours: number): BakeFit {
  const first = fitPlan(plan, fixed, availableHours);
  const spare = preferment?.coldHours ?? 0;
  const { bulk, proof } = phaseHours(plan);
  const shortfall = fixed + bulk + proof - availableHours;
  if (!preferment || spare <= 0 || shortfall <= 0) {
    return { ...first, preferment };
  }
  const cut = Math.min(spare, shortfall);
  const fitted = fitPlan(plan, fixed - cut, availableHours);
  return {
    ...fitted,
    minHours: fitted.minHours - (spare - cut),
    preferment: fitted.possible ? { ...preferment, coldHours: Math.floor((spare - cut) * 4) / 4 } : preferment,
  };
}

// ------------------------------------------------------------------ sections of the bake card

/** A step that builds the preferment, such as "Prepare Sponge" or "Ferment Sponge". */
export function isBuildStep(step: TimelineStep): boolean {
  const title = step.title ?? "";
  return step.phase === "preferment" || (step.phase === "other" && PREFERMENT_WORDS.test(title) && !/\b(add|incorporate)\b/i.test(title));
}

/** A step to show: not skipped, and not a preferment with nothing to build. */
export function isShownStep(step: TimelineStep): boolean {
  return !step.skipped && !(step.phase === "preferment" && step.hours <= 0);
}

export type SectionKind = "preferment" | "dough" | "bake";

export interface BakeSection {
  key: string;
  kind: SectionKind;
  /** The steps in the recipe's order, with their place in the whole timeline. */
  steps: { step: TimelineStep; index: number }[];
}

/**
 * The steps in runs, in the recipe's order: building the preferment, the dough, and the bake from the
 * first bake step on. A run never reorders steps; a build step between dough steps starts a new run.
 */
export function bakeSections(steps: TimelineStep[]): BakeSection[] {
  const bakeAt = steps.findIndex(s => s.phase === "bake");
  const out: BakeSection[] = [];
  steps.forEach((step, index) => {
    const kind: SectionKind = bakeAt >= 0 && index >= bakeAt ? "bake" : isBuildStep(step) ? "preferment" : "dough";
    const last = out[out.length - 1];
    if (last?.kind === kind) {
      last.steps.push({ step, index });
    }
    else {
      out.push({ key: `${kind}-${index}`, kind, steps: [{ step, index }] });
    }
  });
  return out;
}

// ------------------------------------------------------------------ what goes in at each step

export type MixPart = "build" | "final" | "preferment" | "extra";

/** An ingredient to add at a step. */
export interface MixItem {
  key: string;
  name: string;
  /** Grams to add, or null for "as needed". */
  grams: number | null;
  role: string;
  /** Build: into the preferment. Final: into the final dough. Preferment: the whole preferment into the final dough. Extra: outside the dough. */
  part: MixPart;
  /** Ingredient reference ids, to follow links from the recipe steps. */
  references?: string[];
  /** Words to look for in the step text. Defaults to the name's words. */
  keywords?: string[];
}

/**
 * Puts each ingredient at the step that adds it. A step's linked ingredients come first. Otherwise
 * the preferment's part goes to the preferment's steps, the final dough's part to the mixing steps
 * before the bulk rise, and extras such as an egg wash to any step: each to the step that names
 * most of its words, else to the step that builds the preferment or mixes the dough.
 */
export function stepIngredients(items: MixItem[], steps: TimelineStep[]): Record<string, MixItem[]> {
  const out: Record<string, MixItem[]> = Object.fromEntries(steps.map(s => [s.key, []]));
  if (!steps.length) return out;
  const firstRise = steps.findIndex(s => ["bulk", "cold", "proof"].includes(s.phase));
  const beforeRise = (i: number) => firstRise < 0 || i < firstRise;
  const isPrefermentStep = isBuildStep;
  const mixLead = steps.find(s => s.phase === "mix") ?? steps.find(s => !isPrefermentStep(s)) ?? steps[0]!;
  const prefermentLead = steps.find(isPrefermentStep) ?? steps[0]!;

  const candidates: Record<MixPart, TimelineStep[]> = {
    build: steps.filter(isPrefermentStep),
    final: steps.filter((s, i) => beforeRise(i) && !isPrefermentStep(s)),
    preferment: steps.filter((s, i) => beforeRise(i) && !isPrefermentStep(s)),
    extra: steps,
  };
  const fallback: Record<MixPart, TimelineStep> = { build: prefermentLead, final: mixLead, preferment: mixLead, extra: steps[steps.length - 1]! };

  for (const item of items) {
    const pool = candidates[item.part].length ? candidates[item.part] : steps;
    let step = pool.find(s => item.references?.some(r => s.references?.includes(r)));
    if (!step) {
      const words = item.part === "preferment"
        ? ["sponge", "poolish", "biga", "levain", "preferment", "starter", "fermentée", "fermentee", ...(item.keywords ?? keywordsOf(item.name))]
        : item.keywords ?? keywordsOf(item.name);
      let best = 0;
      for (const s of pool) {
        const text = `${s.title ?? ""} ${s.text ?? ""}`.toLowerCase();
        const hits = words.filter(w => mentions(text, w)).length;
        if (hits > best) {
          best = hits;
          step = s;
        }
      }
    }
    out[(step ?? fallback[item.part]).key]!.push(item);
  }
  return out;
}
