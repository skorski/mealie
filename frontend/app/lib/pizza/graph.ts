export function shortName(name: string, max = 14): string {
  return name.length > max ? `${name.slice(0, max - 1)}…` : name;
}

// A long name goes on two lines at the space nearest the middle, so the graph can show it in full.
export function labelLines(name: string, max = 14): string[] {
  if (name.length <= max) return [name];
  const spaces = [...name.matchAll(/ /g)].map(m => m.index);
  if (!spaces.length) return [shortName(name, max + 4)];
  const middle = name.length / 2;
  const cut = spaces.reduce((best, i) => (Math.abs(i - middle) < Math.abs(best - middle) ? i : best));
  return [shortName(name.slice(0, cut), max + 4), shortName(name.slice(cut + 1), max + 4)];
}
