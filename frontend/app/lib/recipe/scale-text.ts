// Scale the amounts in an ingredient line that is only text ("4 tablespoons (57g) butter, softened"), for
// recipes whose ingredients were never parsed into a quantity, a unit and a food.

const UNICODE_FRACTIONS: Record<string, number> = {
  "½": 1 / 2, "⅓": 1 / 3, "⅔": 2 / 3, "¼": 1 / 4, "¾": 3 / 4, "⅕": 1 / 5, "⅖": 2 / 5, "⅗": 3 / 5, "⅘": 4 / 5,
  "⅙": 1 / 6, "⅚": 5 / 6, "⅛": 1 / 8, "⅜": 3 / 8, "⅝": 5 / 8, "⅞": 7 / 8,
}; // prettier-ignore

const UNI = Object.keys(UNICODE_FRACTIONS).join("");
// A mixed number (1 1/2, 1½), a fraction (3/4, ¾), or a whole or decimal number (2, 1.5, 1,000).
const NUMBER = `(?:\\d+\\s+\\d+\\s*[/⁄]\\s*\\d+|\\d+\\s*[${UNI}]|\\d+\\s*[/⁄]\\s*\\d+|\\d{1,3}(?:,\\d{3})+(?:\\.\\d+)?|\\d+(?:\\.\\d+)?|[${UNI}])`;
const RANGE = `${NUMBER}(?:\\s*(?:-|–|—|to|or)\\s*${NUMBER})?`;
const METRIC_UNIT = "(?:kg|g|grams?|kilograms?|ml|mL|l|L|liters?|litres?|milliliters?|millilitres?|cl|dl)";
const UNIT = `(?:${METRIC_UNIT}|oz|ounces?|lbs?|pounds?|cups?|c\\.|tablespoons?|tbsps?|tbs|T\\b|teaspoons?|tsps?|t\\b|pints?|quarts?|qts?|fl\\.?\\s*oz|sticks?)`;

const LEADING = new RegExp(`^(\\s*)(${RANGE})`, "u");
const NUMBER_ONLY = new RegExp(NUMBER, "gu");
// An amount with a unit, inside parentheses ("(57g)", "(1 1/2 cups / 360 ml)") or after "plus".
const CONVERSION = new RegExp(`(${RANGE})(\\s*)(${UNIT})(?![\\p{L}])`, "gu");
const PLUS = new RegExp(`(\\b(?:plus|and|\\+)\\s+)(${RANGE})(\\s*)(${UNIT})(?![\\p{L}])`, "gu");

export function parseAmount(text: string): number | null {
  const value = text.trim().replace(/\s+/g, " ");
  let match = value.match(/^(\d+) (\d+)\s*[/⁄]\s*(\d+)$/);
  if (match) {
    return Number(match[1]) + Number(match[2]) / Number(match[3]);
  }
  match = value.match(new RegExp(`^(\\d+)\\s*([${UNI}])$`, "u"));
  if (match) {
    return Number(match[1]) + UNICODE_FRACTIONS[match[2]!]!;
  }
  match = value.match(/^(\d+)\s*[/⁄]\s*(\d+)$/);
  if (match) {
    return Number(match[2]) ? Number(match[1]) / Number(match[2]) : null;
  }
  if (value in UNICODE_FRACTIONS) {
    return UNICODE_FRACTIONS[value]!;
  }
  const number = Number(value.replace(/,/g, ""));
  return Number.isFinite(number) ? number : null;
}

/** An amount as a cook writes it: halves, thirds, quarters and eighths, else a short decimal. */
export function formatAmount(value: number, decimal = false): string {
  if (decimal || value >= 20) {
    const rounded = value >= 10 ? Math.round(value) : Math.round(value * 10) / 10;
    return String(rounded);
  }
  const whole = Math.floor(value);
  const rest = value - whole;
  let best = { num: 0, den: 1, error: rest };
  for (const den of [2, 3, 4, 8]) {
    const num = Math.round(rest * den);
    const error = Math.abs(rest - num / den);
    if (error < best.error - 1e-9) {
      best = { num, den, error };
    }
  }
  if (best.error > 0.04) {
    return String(Math.round(value * 100) / 100);
  }
  if (best.num === best.den) {
    return String(whole + 1);
  }
  if (best.num === 0) {
    return String(whole);
  }
  const fraction = `${best.num}/${best.den}`;
  return whole ? `${whole} ${fraction}` : fraction;
}

function scaleNumbers(text: string, scale: number, decimal: boolean): string {
  return text.replace(NUMBER_ONLY, (token) => {
    const value = parseAmount(token);
    return value === null ? token : formatAmount(value * scale, decimal || token.includes("."));
  });
}

function isMetric(unit: string) {
  return new RegExp(`^${METRIC_UNIT}$`, "u").test(unit.trim());
}

/** True when the line starts with an amount that scaling can change. */
export function hasScalableAmount(text: string | null | undefined): boolean {
  return !!text && LEADING.test(text);
}

/**
 * Scale the leading amount of a text-only ingredient line, the conversions in parentheses after it, and
 * amounts after "plus". A size in parentheses right after a count ("1 (14 oz) can") is the size of one item
 * and stays as it is. A line that does not start with an amount is returned unchanged.
 */
export function scaleIngredientText(text: string, scale: number): string {
  if (scale === 1 || !Number.isFinite(scale) || scale <= 0) {
    return text;
  }
  const lead = text.match(LEADING);
  if (!lead) {
    return text;
  }
  let rest = text.slice(lead[0].length);
  // "12-ounce bag": the number is the size of one item, and the line has no count to scale.
  if (/^-\s*\p{L}/u.test(rest)) {
    return text;
  }
  const leadUnit = rest.match(new RegExp(`^\\s*(${METRIC_UNIT})(?![\\p{L}])`, "u"));
  const head = lead[1]! + scaleNumbers(lead[2]!, scale, !!leadUnit);

  let kept = "";
  const itemSize = rest.match(/^\s*\([^)]*\)/);
  if (itemSize) {
    kept = itemSize[0];
    rest = rest.slice(kept.length);
  }

  rest = rest.replace(/\([^)]*\)/g, group =>
    group.replace(CONVERSION, (_m, amount: string, space: string, unit: string) =>
      `${scaleNumbers(amount, scale, isMetric(unit))}${space}${unit}`),
  );
  rest = rest.replace(PLUS, (_m, word: string, amount: string, space: string, unit: string) =>
    `${word}${scaleNumbers(amount, scale, isMetric(unit))}${space}${unit}`);
  return head + kept + rest;
}
