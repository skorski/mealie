/** Pure helpers for the Recipe Blend charts, the ingredient builder and the ingredient network. */

export type IngredientChoice = "must" | "auto" | "skip";
export type RangeScale = "log" | "relative";

export interface Choices {
  require: string[];
  avoid: string[];
}

export function choiceOf(choices: Choices, canonical: string): IngredientChoice {
  if (choices.require.includes(canonical)) {
    return "must";
  }
  return choices.avoid.includes(canonical) ? "skip" : "auto";
}

/** Set one ingredient to a choice and return new lists; "auto" removes it from both. */
export function withChoice(choices: Choices, canonical: string, choice: IngredientChoice): Choices {
  const require = choices.require.filter(name => name !== canonical);
  const avoid = choices.avoid.filter(name => name !== canonical);
  if (choice === "must") {
    require.push(canonical);
  }
  else if (choice === "skip") {
    avoid.push(canonical);
  }
  return { require, avoid };
}

/** Click order on a network node: auto, then must, then skip, then auto again. */
export function nextChoice(choice: IngredientChoice): IngredientChoice {
  return choice === "auto" ? "must" : choice === "must" ? "skip" : "auto";
}

export function formatNumber(value: number | null | undefined): string {
  if (value == null) {
    return "–";
  }
  if (value >= 10) {
    return Math.round(value).toString();
  }
  if (value >= 1) {
    return (Math.round(value * 10) / 10).toString();
  }
  return (Math.round(value * 100) / 100).toString();
}

export function formatGrams(value: number | null | undefined): string {
  if (value == null) {
    return "–";
  }
  if (value >= 1000) {
    return `${Math.round(value / 10) / 100} kg`;
  }
  return `${formatNumber(value)} g`;
}

const LOG_FLOOR = 0.1;

/** A shared log axis that shows 0.5% and 100% on one track. Returns its bounds as powers of ten. */
export function logBounds(values: number[]): [number, number] {
  const positive = values.filter(v => v > 0);
  const low = Math.max(LOG_FLOOR, Math.min(...positive, 1));
  const high = Math.max(100, ...positive);
  return [Math.floor(Math.log10(low)), Math.ceil(Math.log10(high))];
}

export function logTicks(bounds: [number, number]): number[] {
  const ticks: number[] = [];
  for (let power = bounds[0]; power <= bounds[1]; power++) {
    ticks.push(10 ** power);
  }
  return ticks;
}

export function logPosition(value: number | null | undefined, bounds: [number, number]): number {
  if (value == null || value <= 0) {
    return 0;
  }
  const clamped = Math.max(10 ** bounds[0], value);
  return clamp(((Math.log10(clamped) - bounds[0]) / (bounds[1] - bounds[0])) * 100);
}

/**
 * Each ingredient gets its own axis from a little below its smallest amount to a little above its
 * largest, so a 1% spice shows its spread as clearly as a 100% flour.
 */
export function relativeBounds(min: number | null | undefined, max: number | null | undefined): [number, number] {
  const low = min ?? 0;
  const high = max ?? low;
  const span = high - low;
  const pad = span > 0 ? span * 0.12 : Math.max(high * 0.25, 0.05);
  return [Math.max(0, low - pad), high + pad];
}

export function relativePosition(value: number | null | undefined, bounds: [number, number]): number {
  if (value == null) {
    return 0;
  }
  const span = bounds[1] - bounds[0];
  return span > 0 ? clamp(((value - bounds[0]) / span) * 100) : 50;
}

function clamp(value: number) {
  return Math.min(100, Math.max(0, value));
}

export interface LayoutNode {
  id: string;
  cluster: number;
  size: number;
}

export interface LayoutEdge {
  source: string;
  target: string;
  strength: number;
}

export interface Point {
  x: number;
  y: number;
}

/** A small seeded random number generator, so the same network always gets the same layout. */
function seeded(seed: number) {
  let state = seed >>> 0 || 1;
  return () => {
    state = (state * 1664525 + 1013904223) >>> 0;
    return state / 2 ** 32;
  };
}

/**
 * A force-directed layout: nodes push each other away, edges pull their ends together, and each cluster
 * pulls its members toward its own centre. Deterministic for the same input. Nodes with a negative cluster
 * have no cluster and stay near the middle.
 */
export function forceLayout(
  nodes: LayoutNode[],
  edges: LayoutEdge[],
  options: { width: number; height: number; iterations?: number; seed?: number } = { width: 800, height: 520 },
): Record<string, Point> {
  const { width, height } = options;
  const iterations = options.iterations ?? 260;
  const random = seeded(options.seed ?? 7);
  // A negative cluster means "no cluster": those nodes settle around the centre.
  const clusters = [...new Set(nodes.map(n => n.cluster).filter(c => c >= 0))].sort((a, b) => a - b);
  const centre = { x: width / 2, y: height / 2 };
  const ring = Math.min(width, height) * 0.36;
  const anchors = new Map(
    clusters.map((cluster, i) => {
      const angle = (i / Math.max(1, clusters.length)) * Math.PI * 2;
      const radius = clusters.length > 1 ? ring : 0;
      return [cluster, { x: centre.x + Math.cos(angle) * radius, y: centre.y + Math.sin(angle) * radius }];
    }),
  );
  const positions: Point[] = nodes.map((node) => {
    const anchor = anchors.get(node.cluster) ?? centre;
    return { x: anchor.x + (random() - 0.5) * 80, y: anchor.y + (random() - 0.5) * 80 };
  });
  const index = new Map(nodes.map((node, i) => [node.id, i]));
  const links = edges
    .map(edge => ({ a: index.get(edge.source), b: index.get(edge.target), strength: edge.strength }))
    .filter((link): link is { a: number; b: number; strength: number } => link.a !== undefined && link.b !== undefined);
  const area = width * height;
  const ideal = Math.sqrt(area / Math.max(1, nodes.length)) * 0.75;

  for (let step = 0; step < iterations; step++) {
    const heat = 1 - step / iterations;
    const force = positions.map(() => ({ x: 0, y: 0 }));
    for (let i = 0; i < positions.length; i++) {
      for (let j = i + 1; j < positions.length; j++) {
        const dx = positions[i]!.x - positions[j]!.x;
        const dy = positions[i]!.y - positions[j]!.y;
        const distance = Math.max(1, Math.hypot(dx, dy));
        const push = (ideal * ideal) / distance / distance;
        force[i]!.x += (dx / distance) * push;
        force[i]!.y += (dy / distance) * push;
        force[j]!.x -= (dx / distance) * push;
        force[j]!.y -= (dy / distance) * push;
      }
    }
    for (const link of links) {
      const dx = positions[link.b]!.x - positions[link.a]!.x;
      const dy = positions[link.b]!.y - positions[link.a]!.y;
      const distance = Math.max(1, Math.hypot(dx, dy));
      const pull = ((distance - ideal * 0.6) / distance) * 0.06 * (0.4 + link.strength);
      force[link.a]!.x += dx * pull;
      force[link.a]!.y += dy * pull;
      force[link.b]!.x -= dx * pull;
      force[link.b]!.y -= dy * pull;
    }
    nodes.forEach((node, i) => {
      const anchor = anchors.get(node.cluster) ?? centre;
      const pull = node.cluster >= 0 ? 0.045 : 0.01;
      force[i]!.x += (anchor.x - positions[i]!.x) * pull + (centre.x - positions[i]!.x) * 0.004;
      force[i]!.y += (anchor.y - positions[i]!.y) * pull + (centre.y - positions[i]!.y) * 0.004;
    });
    const limit = 18 * heat + 0.5;
    positions.forEach((point, i) => {
      const length = Math.hypot(force[i]!.x, force[i]!.y);
      const scale = length > limit ? limit / length : 1;
      point.x += force[i]!.x * scale;
      point.y += force[i]!.y * scale;
    });
  }

  const margin = 36;
  const xs = positions.map(p => p.x);
  const ys = positions.map(p => p.y);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const fit = Math.min((width - 2 * margin) / Math.max(1, maxX - minX), (height - 2 * margin) / Math.max(1, maxY - minY), 1.6);
  const offsetX = (width - (maxX - minX) * fit) / 2;
  const offsetY = (height - (maxY - minY) * fit) / 2;
  return Object.fromEntries(
    nodes.map((node, i) => [
      node.id,
      { x: Math.round((positions[i]!.x - minX) * fit + offsetX), y: Math.round((positions[i]!.y - minY) * fit + offsetY) },
    ]),
  );
}

/** Keep the strongest links of each ingredient, so a dense network stays readable. */
export function strongestEdges<T extends LayoutEdge>(edges: T[], perNode: number, minimum: number): T[] {
  const sorted = [...edges].filter(edge => edge.strength >= minimum).sort((a, b) => b.strength - a.strength);
  const counts = new Map<string, number>();
  const kept: T[] = [];
  for (const edge of sorted) {
    const a = counts.get(edge.source) ?? 0;
    const b = counts.get(edge.target) ?? 0;
    if (a < perNode || b < perNode) {
      kept.push(edge);
      counts.set(edge.source, a + 1);
      counts.set(edge.target, b + 1);
    }
  }
  return kept;
}

/** Seconds as "m:ss", or "h:mm:ss" for an hour or more. */
export function formatClock(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const rest = String(total % 60).padStart(2, "0");
  return hours ? `${hours}:${String(minutes).padStart(2, "0")}:${rest}` : `${minutes}:${rest}`;
}
