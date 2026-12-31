/** Pure layout for the Dough Report's small scatter plots: domains, ticks, boxes and label spots. */

interface Range {
  min: number;
  max: number;
  sweet: [number, number];
}

export interface ScatterFamily {
  key: string;
  name: string;
  color: string;
  reference: boolean;
  rx: Range;
  ry: Range;
}

export interface ScatterDot {
  key: string;
  x: number;
  y: number;
  color: string;
}

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

interface Tick {
  value: number;
  at: number;
}

export interface ScatterLayout {
  width: number;
  height: number;
  plot: Rect;
  xTicks: Tick[];
  yTicks: Tick[];
  boxes: (Rect & { family: ScatterFamily })[];
  labels: (Rect & { family: ScatterFamily })[];
  dots: (ScatterDot & { cx: number; cy: number })[];
}

const SIZE = { width: 440, height: 300, left: 46, right: 12, top: 12, bottom: 40 };

const CHAR_WIDTH = 5.3;
const LABEL_HEIGHT = 11;
const MIN_BOX = 5;

/** The smallest and largest value, padded by 5% on each side and never below zero. */
export function paddedDomain(values: number[]): [number, number] {
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const pad = (hi - lo) * 0.05 || 1;
  return [Math.max(0, lo - pad), hi + pad];
}

/** A round step (1, 2 or 5 times a power of ten) close to `raw`. */
export function niceStep(raw: number): number {
  const power = 10 ** Math.floor(Math.log10(raw));
  const m = raw / power;
  const factor = m < 1.5 ? 1 : m < 3 ? 2 : m < 7 ? 5 : 10;
  return factor * power;
}

/** Round values inside the domain, about five of them. */
export function niceTicks(lo: number, hi: number, count = 5): number[] {
  const step = niceStep((hi - lo) / count);
  const ticks: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) {
    ticks.push(Number(v.toFixed(2)));
  }
  return ticks;
}

export function overlaps(a: Rect, b: Rect): boolean {
  return a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
}

function inside(r: Rect, bounds: Rect) {
  return r.x >= bounds.x && r.x + r.w <= bounds.x + bounds.w && r.y >= bounds.y && r.y + r.h <= bounds.y + bounds.h;
}

/** Places to try for a label, nearest first: right, left, above, below, centered, then stepping up and down the sides. */
function candidates(box: Rect, w: number, h: number): Rect[] {
  const cx = box.x + box.w / 2;
  const mid = box.y + box.h / 2 - h / 2;
  const right = box.x + box.w + 4;
  const left = box.x - w - 4;
  const spots: [number, number][] = [
    [right, mid],
    [left, mid],
    [box.x, box.y - h - 2],
    [box.x, box.y + box.h + 2],
    [cx - w / 2, box.y - h - 2],
    [cx - w / 2, box.y + box.h + 2],
  ];
  for (let d = 1; d <= 4; d++) {
    spots.push([right, mid - d * 12], [right, mid + d * 12], [left, mid - d * 12], [left, mid + d * 12]);
  }
  return spots.map(([x, y]) => ({ x, y, w, h }));
}

/**
 * A label spot for each box: the first candidate inside the plot that covers no box and no label
 * placed before it, else one that covers only boxes, else the first candidate.
 */
export function placeLabels(boxes: Rect[], names: string[], bounds: Rect): Rect[] {
  const placed: Rect[] = [];
  boxes.forEach((box, i) => {
    const spots = candidates(box, (names[i] ?? "").length * CHAR_WIDTH + 4, LABEL_HEIGHT);
    const clearOfLabels = (r: Rect) => inside(r, bounds) && !placed.some(p => overlaps(r, p));
    const spot = spots.find(r => clearOfLabels(r) && !boxes.some(b => overlaps(r, b)))
      ?? spots.find(clearOfLabels)
      ?? spots[0]!;
    placed.push(spot);
  });
  return placed;
}

function linear(domain: [number, number], from: number, to: number) {
  return (v: number) => from + ((v - domain[0]) / (domain[1] - domain[0])) * (to - from);
}

/** Everything a scatter plot draws, in SVG units. */
export function layoutScatter(families: ScatterFamily[], dots: ScatterDot[]): ScatterLayout {
  const { width, height, left, right, top, bottom } = SIZE;
  const plot = { x: left, y: top, w: width - left - right, h: height - top - bottom };
  const xDomain = paddedDomain([...families.flatMap(f => [f.rx.min, f.rx.max]), ...dots.map(d => d.x)]);
  const yDomain = paddedDomain([...families.flatMap(f => [f.ry.min, f.ry.max]), ...dots.map(d => d.y)]);
  const X = linear(xDomain, plot.x, plot.x + plot.w);
  const Y = linear(yDomain, plot.y + plot.h, plot.y);
  const boxes = families.map((family) => {
    const x = X(family.rx.sweet[0]);
    const y = Y(family.ry.sweet[1]);
    return { family, x, y, w: Math.max(MIN_BOX, X(family.rx.sweet[1]) - x), h: Math.max(MIN_BOX, Y(family.ry.sweet[0]) - y) };
  });
  const spots = placeLabels(boxes, families.map(f => f.name), plot);
  return {
    width,
    height,
    plot,
    xTicks: niceTicks(...xDomain).map(value => ({ value, at: X(value) })),
    yTicks: niceTicks(...yDomain).map(value => ({ value, at: Y(value) })),
    boxes,
    labels: spots.map((spot, i) => ({ ...spot, family: families[i]! })),
    dots: dots.map(d => ({ ...d, cx: X(d.x), cy: Y(d.y) })),
  };
}
