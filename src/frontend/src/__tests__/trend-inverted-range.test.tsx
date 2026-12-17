/**
 * INVERTED-RANGE-NONE: a reference range whose low is above its high is read as no range (owner INVERTED-RANGE,
 * 2026-12-09). No band, no edges, no range words, and no dot is called above, below or within.
 *
 * HC-IRN-001 an inverted series pair (90/70): no band, no edge, no triangle, no range words, the no-range wording
 * HC-IRN-002 a point whose own pair is inverted has no own range and is read against a valid series band
 * HC-IRN-003 equal bounds (5/5) are a range: still drawn, still compared
 * HC-IRN-004 a valid pair (70/90) is unchanged (the positive control for 001: same points, the bounds swapped)
 * HC-IRN-005 a stepped band with one inverted report draws no band for that run, and the slices around it stay
 * HC-IRN-006 bandOfValue (the Results page badge) reads an inverted pair as no range
 */
import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, render, screen, within } from '@testing-library/react';
import { RangeRibbon, bandOfValue, ownRangeOf } from '@/components/results/RangeRibbon';
import type { TrendData, TrendPoint } from '@/services/types';

const HEADER_OWN = "Against each report's range";
const HEADER_CHART = "Against this chart's range";
const NO_RANGE_CAPTION = 'No reference range on the reports';
const NO_RANGE_WORDS = 'No reference range for this chart';
const STEPPED_CAPTION = 'Shaded band: the reference range printed on each report.';
const RANGE_WORDS = /above|below|within|disagree/i;

// The plot, in user units (RangeRibbon: viewBox 320 x 160, PAD_X 16, PLOT_TOP 24, PLOT_FOOT 24).
const LEFT = 16;
const RIGHT = 304;
const TOP = 24;
const BOTTOM = 136;

function point(date: string, value: number, extra: Partial<TrendPoint> = {}): TrendPoint {
  return {
    date,
    value,
    unit: 'mg/dL',
    is_abnormal: false,
    flag: null,
    doc_id: `doc-${date.slice(0, 10)}`,
    extraction_confidence: null,
    user_verified: true,
    ...extra,
  };
}

function trend(points: TrendPoint[], over: Partial<TrendData> = {}): TrendData {
  return {
    analyte_canonical: 'glucose',
    analyte_display_name: 'Glucose',
    unit: 'mg/dL',
    ref_low: 70,
    ref_high: 90,
    data_points: points,
    summary: '',
    ...over,
  };
}

interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

function num(el: Element, name: string): number {
  return Number(el.getAttribute(name));
}

function bandRects(root: ParentNode): Rect[] {
  return Array.from(root.querySelectorAll('rect[data-band]'))
    .map((el) => ({ x: num(el, 'x'), y: num(el, 'y'), width: num(el, 'width'), height: num(el, 'height') }))
    .sort((a, b) => a.x - b.x);
}

function edges(root: ParentNode): { kind: string; x1: number; x2: number }[] {
  return Array.from(root.querySelectorAll('line[data-band-edge]'))
    .map((el) => ({ kind: el.getAttribute('data-band-edge') ?? '', x1: num(el, 'x1'), x2: num(el, 'x2') }))
    .sort((a, b) => a.x1 - b.x1 || a.kind.localeCompare(b.kind));
}

function sides(root: ParentNode): (string | null)[] {
  return Array.from(root.querySelectorAll('g[data-point-index]')).map((el) => el.getAttribute('data-side'));
}

function dots(root: ParentNode): { x: number; y: number }[] {
  return Array.from(root.querySelectorAll('circle[data-marker]')).map((el) => ({ x: num(el, 'cx'), y: num(el, 'cy') }));
}

// y of a value, for a y-domain that holds exactly `domain` (15% padding each side, as RangeRibbon pads it).
function yOfDomain(domain: number[]): (v: number) => number {
  const min = Math.min(...domain);
  const max = Math.max(...domain);
  const pad = (max - min) * 0.15;
  const lo = min - pad;
  const hi = max + pad;
  return (v) => BOTTOM - ((v - lo) / (hi - lo)) * (BOTTOM - TOP);
}

function rowFor(label: string): HTMLElement {
  return screen.getByRole('row', { name: new RegExp(label) });
}

// The three dates used throughout: one inside 70-90, one above it, one below it.
const THREE = [
  point('2026-01-05T00:00:00', 80),
  point('2026-03-05T00:00:00', 95),
  point('2026-05-05T00:00:00', 60),
];

afterEach(cleanup);

describe('HC-IRN-001 an inverted series pair is read as no range', () => {
  const inverted = trend(THREE, { ref_low: 90, ref_high: 70 });

  it('HC-IRN-001: no band, no edge and no triangle are drawn', () => {
    const { container } = render(<RangeRibbon trend={inverted} />);
    expect(bandRects(container)).toHaveLength(0);
    expect(edges(container)).toHaveLength(0);
    expect(container.querySelectorAll('[data-triangle]')).toHaveLength(0);
  });

  it('HC-IRN-001: no dot is above, below or within, the dot at 80 included', () => {
    const { container } = render(<RangeRibbon trend={inverted} />);
    expect(sides(container)).toEqual(['none', 'none', 'none']);
  });

  it('HC-IRN-001: the page carries no range words and neither bound, and uses the no-range wording', () => {
    const { container } = render(<RangeRibbon trend={inverted} />);
    const figure = container.querySelector('figure');
    expect(figure?.textContent).not.toMatch(RANGE_WORDS);
    expect(figure?.textContent).not.toMatch(/90|70/);
    expect(container.querySelector('figcaption')?.textContent).toBe(NO_RANGE_CAPTION);
    expect(screen.getByRole('columnheader', { name: HEADER_CHART })).toBeInTheDocument();
    for (const label of ['Jan 5, 2026', 'Mar 5, 2026', 'May 5, 2026']) {
      expect(within(rowFor(label)).getByText(NO_RANGE_WORDS)).toBeInTheDocument();
    }
    expect(container.querySelector('[data-different-ranges]')).toBeNull();
  });

  it('HC-IRN-001: the slider text and the readout carry no range words', () => {
    const { container } = render(<RangeRibbon trend={inverted} />);
    const slider = screen.getByRole('slider');
    expect(slider.getAttribute('aria-valuetext')).not.toMatch(RANGE_WORDS);
    expect(container.querySelector('[data-readout]')?.textContent).not.toMatch(RANGE_WORDS);
  });

  it('HC-IRN-001: the inverted bounds do not stretch the scale; the dots are placed by the values alone', () => {
    const { container } = render(<RangeRibbon trend={trend(THREE, { ref_low: 300, ref_high: 10 })} />);
    const y = yOfDomain([80, 95, 60]);
    const drawn = dots(container);
    expect(drawn).toHaveLength(3);
    [80, 95, 60].forEach((value, i) => expect(drawn[i].y).toBeCloseTo(y(value), 6));
  });

  it('HC-IRN-001: a directional flag on a point with an inverted series pair is not called a conflict', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend([point('2026-01-05T00:00:00', 80, { flag: 'H', is_abnormal: true })], { ref_low: 90, ref_high: 70 })}
      />
    );
    expect(sides(container)).toEqual(['none']);
    expect(container.querySelector('figure')?.textContent).not.toMatch(RANGE_WORDS);
  });
});

describe('HC-IRN-002 an inverted own pair is no own range', () => {
  it('HC-IRN-002: ownRangeOf returns null for an inverted pair, and the pair for a valid one', () => {
    expect(ownRangeOf(point('2026-01-05T00:00:00', 80, { ref_low: 90, ref_high: 70 }))).toBeNull();
    expect(ownRangeOf(point('2026-01-05T00:00:00', 80, { ref_low: 70, ref_high: 90 }))).toEqual({ low: 70, high: 90 });
  });

  it('HC-IRN-002: the point falls back to the valid series band, in the chart\'s words', () => {
    const { container } = render(
      <RangeRibbon trend={trend([point('2026-01-05T00:00:00', 95, { ref_low: 100, ref_high: 50 })])} />
    );
    // 95 is "within" neither reading of 100/50 as drawn; against the series 70-90 it is above.
    expect(sides(container)).toEqual(['above']);
    expect(within(rowFor('Jan 5, 2026')).getByText('Above the range used for this chart')).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: HEADER_CHART })).toBeInTheDocument();
    expect(screen.queryByRole('columnheader', { name: HEADER_OWN })).toBeNull();
    expect(container.querySelector('figure')?.textContent).not.toMatch(/this report's range/);
    expect(container.querySelector('figure')?.textContent).not.toMatch(/100|50/);
    const rects = bandRects(container);
    expect(rects).toHaveLength(1);
    expect(rects[0].x).toBeCloseTo(LEFT, 6);
    expect(rects[0].width).toBeCloseTo(RIGHT - LEFT, 6);
    const y = yOfDomain([95, 70, 90]);
    expect(rects[0].y).toBeCloseTo(y(90), 6);
    expect(rects[0].height).toBeCloseTo(y(70) - y(90), 6);
    expect(container.querySelector('figcaption')?.textContent).toBe('Reference range used for this chart: 70-90 mg/dL');
  });

  it('HC-IRN-002: with no series range either, the point has no range at all', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend([point('2026-01-05T00:00:00', 95, { ref_low: 100, ref_high: 50, flag: 'H' })], {
          ref_low: null,
          ref_high: null,
        })}
      />
    );
    expect(sides(container)).toEqual(['none']);
    expect(bandRects(container)).toHaveLength(0);
    expect(edges(container)).toHaveLength(0);
    expect(container.querySelector('figure')?.textContent).not.toMatch(RANGE_WORDS);
    expect(container.querySelector('figcaption')?.textContent).toBe(NO_RANGE_CAPTION);
  });
});

describe('HC-IRN-003 equal bounds are a one-value range, not an inverted one', () => {
  it('HC-IRN-003: a 5/5 series pair draws its band and both edges and places the dots', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend(
          [point('2026-01-05T00:00:00', 5), point('2026-03-05T00:00:00', 6), point('2026-05-05T00:00:00', 4)],
          { ref_low: 5, ref_high: 5 }
        )}
      />
    );
    expect(bandRects(container)).toHaveLength(1);
    expect(edges(container).map((e) => e.kind)).toEqual(['high', 'low']);
    expect(sides(container)).toEqual(['within', 'above', 'below']);
    expect(container.querySelector('figcaption')?.textContent).toBe('Reference range used for this chart: 5-5 mg/dL');
  });

  it('HC-IRN-003: a 5/5 own pair is still an own range', () => {
    expect(ownRangeOf(point('2026-01-05T00:00:00', 5, { ref_low: 5, ref_high: 5 }))).toEqual({ low: 5, high: 5 });
    render(<RangeRibbon trend={trend([point('2026-01-05T00:00:00', 6, { ref_low: 5, ref_high: 5 })])} />);
    expect(within(rowFor('Jan 5, 2026')).getByText("Above this report's range (5-5 mg/dL)")).toBeInTheDocument();
  });
});

describe('HC-IRN-004 a valid pair is unchanged (positive control)', () => {
  it('HC-IRN-004: the same three points against 70/90 get a band, both edges, sides, triangles and words', () => {
    const { container } = render(<RangeRibbon trend={trend(THREE)} />);
    const rects = bandRects(container);
    expect(rects).toHaveLength(1);
    const y = yOfDomain([80, 95, 60, 70, 90]);
    expect(rects[0].y).toBeCloseTo(y(90), 6);
    expect(rects[0].height).toBeCloseTo(y(70) - y(90), 6);
    expect(edges(container).map((e) => e.kind)).toEqual(['high', 'low']);
    expect(sides(container)).toEqual(['within', 'above', 'below']);
    expect(
      Array.from(container.querySelectorAll('[data-triangle]')).map((el) => el.getAttribute('data-triangle'))
    ).toEqual(['above', 'below']);
    expect(container.querySelector('figcaption')?.textContent).toBe('Reference range used for this chart: 70-90 mg/dL');
    expect(within(rowFor('Jan 5, 2026')).getByText('Within the range used for this chart')).toBeInTheDocument();
    expect(within(rowFor('Mar 5, 2026')).getByText('Above the range used for this chart')).toBeInTheDocument();
    expect(within(rowFor('May 5, 2026')).getByText('Below the range used for this chart')).toBeInTheDocument();
  });

  it('HC-IRN-004: one-bound pairs are unchanged (an edge, no fill)', () => {
    const { container } = render(<RangeRibbon trend={trend(THREE, { ref_low: null, ref_high: 90 })} />);
    expect(bandRects(container)).toHaveLength(0);
    expect(edges(container).map((e) => e.kind)).toEqual(['high']);
    expect(sides(container)).toEqual(['within', 'above', 'within']);
  });
});

describe('HC-IRN-005 a stepped band with one inverted report', () => {
  const POINTS = [
    point('2026-01-05T00:00:00', 80, { ref_low: 70, ref_high: 90 }),
    point('2026-03-05T00:00:00', 80, { ref_low: 99, ref_high: 65 }),
    point('2026-05-05T00:00:00', 80, { ref_low: 75, ref_high: 95 }),
  ];

  it('HC-IRN-005: with no series range, the inverted run has no band or edge and the two valid slices stay', () => {
    const { container } = render(<RangeRibbon trend={trend(POINTS, { ref_low: null, ref_high: null })} />);
    const xs = dots(container).map((d) => d.x);
    const rects = bandRects(container);
    expect(rects).toHaveLength(2);
    const firstEnd = (xs[0] + xs[1]) / 2;
    const lastStart = (xs[1] + xs[2]) / 2;
    expect(rects[0].x).toBeCloseTo(LEFT, 6);
    expect(rects[0].x + rects[0].width).toBeCloseTo(firstEnd, 6);
    expect(rects[1].x).toBeCloseTo(lastStart, 6);
    expect(rects[1].x + rects[1].width).toBeCloseTo(RIGHT, 6);
    // No edge starts inside the inverted run.
    const drawn = edges(container);
    expect(drawn).toHaveLength(4);
    expect(drawn.every((e) => e.x2 <= firstEnd + 1e-6 || e.x1 >= lastStart - 1e-6)).toBe(true);
    // 99 and 65 are not in the scale: the bounds drawn are 70, 90, 75 and 95.
    const y = yOfDomain([80, 70, 90, 75, 95]);
    expect(rects[0].y).toBeCloseTo(y(90), 6);
    expect(rects[1].y).toBeCloseTo(y(95), 6);
    expect(sides(container)).toEqual(['within', 'none', 'within']);
    expect(within(rowFor('Mar 5, 2026')).getByText(NO_RANGE_WORDS)).toBeInTheDocument();
    expect(within(rowFor('Jan 5, 2026')).getByText("Within this report's range (70-90 mg/dL)")).toBeInTheDocument();
    expect(container.querySelector('figcaption')?.textContent).toBe(STEPPED_CAPTION);
    expect(container.querySelector('figure')?.textContent).not.toMatch(/99|65/);
  });

  it('HC-IRN-005: with a valid series range, the inverted report is a report with no range and uses the series band', () => {
    const { container } = render(<RangeRibbon trend={trend(POINTS, { ref_low: 60, ref_high: 100 })} />);
    expect(bandRects(container)).toHaveLength(3);
    expect(sides(container)).toEqual(['within', 'within', 'within']);
    expect(within(rowFor('Mar 5, 2026')).getByText('Within the range used for this chart')).toBeInTheDocument();
    expect(container.querySelector('figcaption')?.textContent).toBe(
      `${STEPPED_CAPTION} For a report with no range, the chart uses 60-100 mg/dL.`
    );
    expect(container.querySelector('figure')?.textContent).not.toMatch(/99|65/);
  });
});

describe('HC-IRN-006 bandOfValue reads an inverted pair as no range', () => {
  it('HC-IRN-006: inverted is none; valid, equal and one-bound pairs are unchanged', () => {
    expect(bandOfValue(80, 90, 70)?.side).toBe('none');
    expect(bandOfValue(95, 90, 70)?.side).toBe('none');
    expect(bandOfValue(60, 90, 70)?.side).toBe('none');
    expect(bandOfValue(80, 70, 90)?.side).toBe('within');
    expect(bandOfValue(95, 70, 90)?.side).toBe('above');
    expect(bandOfValue(60, 70, 90)?.side).toBe('below');
    expect(bandOfValue(5, 5, 5)?.side).toBe('within');
    expect(bandOfValue(95, null, 90)?.side).toBe('above');
    expect(bandOfValue(80, null, null)?.side).toBe('none');
  });
});
