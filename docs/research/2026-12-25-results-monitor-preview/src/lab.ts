import type { Measurement, RangePlace } from './types';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** Dates are split by hand: `new Date('2026-04-10')` is midnight UTC, which is April 9 in the Americas. */
export function dateParts(iso: string) {
  const [year = 0, month = 1, day = 1] = iso.split('-').map(Number);
  return { year, month: MONTHS[month - 1] ?? '', day, time: Date.UTC(year, month - 1, day) };
}
export const shortDate = (iso: string) => `${dateParts(iso).month} ${dateParts(iso).day}`;
export const longDate = (iso?: string) => (iso ? `${shortDate(iso)}, ${dateParts(iso).year}` : 'No date on report');

export function rangePlace({ value, low, high }: Pick<Measurement, 'value' | 'low' | 'high'>): RangePlace {
  if (low == null && high == null) return 'none';
  if (high != null && value > high) return 'above';
  if (low != null && value < low) return 'below';
  return 'within';
}

/** The words the app approved, minus one "the" so the badge fits beside the value. Never "normal" or "abnormal". */
export const PLACE_WORDS: Record<RangePlace, string> = {
  above: "Above report's range",
  below: "Below report's range",
  within: 'In range',
  none: 'No range on report',
};

export function rangeWords({ low, high, unit }: Pick<Measurement, 'low' | 'high' | 'unit'>): string {
  if (low != null && high != null) return `${low} to ${high} ${unit}`;
  if (low != null) return `${low} ${unit} or higher`;
  if (high != null) return `${high} ${unit} or lower`;
  return 'Not printed on the report';
}

/** Says which way the number moved. It never says whether that is good or bad. */
export function changeWords(latest: Measurement, previous: Measurement): string {
  const change = Number((latest.value - previous.value).toFixed(2));
  const when = previous.date ? `on ${shortDate(previous.date)}` : 'before';
  if (change === 0) return `Same as ${when}`;
  return `${Math.abs(change)} ${change > 0 ? 'higher' : 'lower'} than ${when}`;
}

/** Undated values sort last. */
export const newestFirst = (a: Measurement, b: Measurement) => (b.date ?? '').localeCompare(a.date ?? '');

/** The report printed H or L beside a number its own range does not call high or low. */
export function flagDisagrees(item: Measurement): boolean {
  const place = rangePlace(item);
  return item.printedFlag != null && place !== 'none' && place !== (item.printedFlag === 'H' ? 'above' : 'below');
}

export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/**
 * A smooth curve that never rises above or dips below the readings it joins (monotone cubic, Fritsch and Carlson).
 * An ordinary Bezier spline overshoots, which would draw glucose values nobody measured.
 */
export function monotonePath(points: { x: number; y: number }[]): string {
  const n = points.length;
  if (n === 0) return '';
  const at = (i: number) => points[i]!;
  let path = `M${at(0).x},${at(0).y}`;
  if (n === 1) return path;
  const slope = Array.from({ length: n - 1 }, (_, i) => (at(i + 1).y - at(i).y) / (at(i + 1).x - at(i).x));
  const tangent = points.map((_, i) => {
    if (i === 0) return slope[0]!;
    if (i === n - 1) return slope[n - 2]!;
    const [before, after] = [slope[i - 1]!, slope[i]!];
    return before * after <= 0 ? 0 : (2 * before * after) / (before + after);
  });
  for (let i = 0; i < n - 1; i += 1) {
    const third = (at(i + 1).x - at(i).x) / 3;
    path += `C${at(i).x + third},${at(i).y + tangent[i]! * third} ${at(i + 1).x - third},${at(i + 1).y - tangent[i + 1]! * third} ${at(i + 1).x},${at(i + 1).y}`;
  }
  return path;
}
