/**
 * TPR-STEPPED-BAND: when the reports' ranges differ, the shaded band is drawn in slices, so each dot sits inside the
 * band of its own report's range. Slices change at the midpoint between neighbouring report dates.
 *
 * HC-TSB-001 two ranges: two rects that meet at the midpoint, each with its own y and height
 * HC-TSB-002 every dot's x lies inside the slice drawn from its own range (first and last dots included)
 * HC-TSB-003 adjacent slices with the same range merge into one rect
 * HC-TSB-004 nothing differs: the markup is identical to the one captured before the change
 * HC-TSB-005 a point with no own range gets the series band in its slice, and the caption says so
 * HC-TSB-006 a one-bound slice draws an edge and no fill
 * HC-TSB-007 two same-date points with different ranges leave that slice with no band
 * HC-TSB-008 a single point with its own range: one full-width band, today's caption with its numbers
 * HC-TSB-009 hideUnverified builds the slices from the visible points only
 * HC-TSB-010 every drawn bound lies inside the plot
 * HC-TSB-011 the exported SVG holds the stepped rects and no range numbers, aria or data-side
 * HC-TSB-012 every edge is horizontal; the stepped captions use none of the words normal, abnormal, diagnos
 * HC-TSB-013 only same-date conflicting ranges: no band, no edge, the stepped caption and the different-ranges caption
 */
import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, render } from '@testing-library/react';
import { RangeRibbon, serializeRangeRibbonSvg } from '@/components/results/RangeRibbon';
import type { TrendData, TrendPoint } from '@/services/types';
import fixture from './trend-stepped-band.fixture.json';

const STEPPED_CAPTION = 'Shaded band: the reference range printed on each report.';
const DIFFERENT_CAPTION =
  'Your reports show different ranges, so the shaded band changes from one report to the next. Each result is compared with the range on its own report. The band changes halfway between two report dates.';

// The plot, in user units (RangeRibbon: viewBox 320 x 160, PAD_X 16, PLOT_TOP 24, PLOT_FOOT 24).
const LEFT = 16;
const RIGHT = 304;
const TOP = 24;
const BOTTOM = 136;

function point(date: string, value: number, extra: Partial<TrendPoint> = {}): TrendPoint {
  return {
    date,
    value,
    unit: 'g/dL',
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
    analyte_canonical: 'hemoglobin',
    analyte_display_name: 'Hemoglobin',
    unit: 'g/dL',
    ref_low: 13.5,
    ref_high: 17.5,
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

function edges(root: ParentNode): { kind: string; x1: number; x2: number; y: number }[] {
  return Array.from(root.querySelectorAll('line[data-band-edge]'))
    .map((el) => ({
      kind: el.getAttribute('data-band-edge') ?? '',
      x1: num(el, 'x1'),
      x2: num(el, 'x2'),
      y: num(el, 'y1'),
    }))
    .sort((a, b) => a.x1 - b.x1 || a.y - b.y);
}

function dotXs(root: ParentNode): number[] {
  return Array.from(root.querySelectorAll('circle[data-marker]')).map((el) => num(el, 'cx'));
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

function bandOf(y: (v: number) => number, low: number, high: number): { y: number; height: number } {
  return { y: y(high), height: y(low) - y(high) };
}

// The midpoint rule: the first slice starts at the plot's left edge, each inner edge is the midpoint of the two
// neighbouring dots' cx, and the last slice ends at the plot's right edge. `rects` and `xs` are both left to right.
function expectSlicesAtMidpoints(rects: Rect[], xs: number[]): void {
  expect(rects).toHaveLength(xs.length);
  xs.forEach((_, i) => {
    const x1 = i === 0 ? LEFT : (xs[i - 1] + xs[i]) / 2;
    const x2 = i === xs.length - 1 ? RIGHT : (xs[i] + xs[i + 1]) / 2;
    expect(rects[i].x).toBeCloseTo(x1, 6);
    expect(rects[i].width).toBeCloseTo(x2 - x1, 6);
  });
}

function figcaption(root: ParentNode): string {
  return root.querySelector('figcaption')?.textContent ?? '';
}

afterEach(cleanup);

describe('HC-TSB-001 two ranges draw two slices that meet at the midpoint', () => {
  const data = trend([
    point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15 }),
    point('2026-03-05T00:00:00', 15, { ref_low: 13.5, ref_high: 17.5 }),
  ]);

  it('HC-TSB-001: two rects, the first to the midpoint x, the second from it, each at its own y and height', () => {
    const { container } = render(<RangeRibbon trend={data} />);
    const rects = bandRects(container);
    expect(rects).toHaveLength(2);
    const mid = (LEFT + RIGHT) / 2;
    expect(rects[0].x).toBeCloseTo(LEFT, 6);
    expect(rects[0].x + rects[0].width).toBeCloseTo(mid, 6);
    expect(rects[1].x).toBeCloseTo(mid, 6);
    expect(rects[1].x + rects[1].width).toBeCloseTo(RIGHT, 6);
    const y = yOfDomain([13, 15, 12, 15, 13.5, 17.5]);
    const first = bandOf(y, 12, 15);
    const second = bandOf(y, 13.5, 17.5);
    expect(rects[0].y).toBeCloseTo(first.y, 6);
    expect(rects[0].height).toBeCloseTo(first.height, 6);
    expect(rects[1].y).toBeCloseTo(second.y, 6);
    expect(rects[1].height).toBeCloseTo(second.height, 6);
  });

  it('HC-TSB-001: the stepped figcaption and the different-ranges caption, once each, and no second band caption', () => {
    const { container } = render(<RangeRibbon trend={data} />);
    expect(figcaption(container)).toBe(STEPPED_CAPTION);
    const different = container.querySelectorAll('[data-different-ranges]');
    expect(different).toHaveLength(1);
    expect(different[0].textContent).toBe(DIFFERENT_CAPTION);
    expect(container.textContent).not.toContain('Reference range used for this chart');
  });
});

describe('HC-TSB-002 every dot sits inside the slice of its own range', () => {
  const ranges = [
    { low: 12, high: 15 },
    { low: 13.5, high: 17.5 },
    { low: 14, high: 19 },
  ];
  const data = trend([
    point('2026-01-05T00:00:00', 13, { ref_low: ranges[0].low, ref_high: ranges[0].high }),
    point('2026-02-14T00:00:00', 15, { ref_low: ranges[1].low, ref_high: ranges[1].high }),
    point('2026-04-05T00:00:00', 17, { ref_low: ranges[2].low, ref_high: ranges[2].high }),
  ]);

  it('HC-TSB-002: first, middle and last dot each lie within a non-empty rect drawn at its own range', () => {
    const { container } = render(<RangeRibbon trend={data} />);
    const rects = bandRects(container);
    expect(rects).toHaveLength(3);
    const y = yOfDomain([13, 15, 17, 12, 15, 13.5, 17.5, 14, 19]);
    const xs = dotXs(container);
    expect(xs).toHaveLength(3);
    ranges.forEach((range, i) => {
      const expected = bandOf(y, range.low, range.high);
      const own = rects.filter(
        (r) => Math.abs(r.y - expected.y) < 1e-6 && Math.abs(r.height - expected.height) < 1e-6
      );
      expect(own).toHaveLength(1);
      expect(own[0].width).toBeGreaterThan(0);
      expect(xs[i]).toBeGreaterThanOrEqual(own[0].x - 1e-9);
      expect(xs[i]).toBeLessThanOrEqual(own[0].x + own[0].width + 1e-9);
    });
    // the slices cover the plot from edge to edge
    expect(rects[0].x).toBeCloseTo(LEFT, 6);
    expect(rects[2].x + rects[2].width).toBeCloseTo(RIGHT, 6);
  });

  it('HC-TSB-002: three unevenly spaced dates (Jan 1, Feb 1, Jun 1): exact slice x and width from the dots\' midpoints', () => {
    const uneven = trend([
      point('2026-01-01T00:00:00', 13, { ref_low: ranges[0].low, ref_high: ranges[0].high }),
      point('2026-02-01T00:00:00', 15, { ref_low: ranges[1].low, ref_high: ranges[1].high }),
      point('2026-06-01T00:00:00', 17, { ref_low: ranges[2].low, ref_high: ranges[2].high }),
    ]);
    const { container } = render(<RangeRibbon trend={uneven} />);
    const rects = bandRects(container);
    const xs = dotXs(container).sort((a, b) => a - b);
    expect(xs).toHaveLength(3);
    // the dots are far from evenly spaced, so a slice that started at its own dot could not match these midpoints
    expect(xs[1] - xs[0]).toBeLessThan((xs[2] - xs[1]) / 2);
    expectSlicesAtMidpoints(rects, xs);
    // each slice holds its own range
    const y = yOfDomain([13, 15, 17, 12, 15, 13.5, 17.5, 14, 19]);
    ranges.forEach((range, i) => {
      const expected = bandOf(y, range.low, range.high);
      expect(rects[i].y).toBeCloseTo(expected.y, 6);
      expect(rects[i].height).toBeCloseTo(expected.height, 6);
    });
  });
});

describe('HC-TSB-003 adjacent slices with the same range merge', () => {
  it('HC-TSB-003: the first two reports share a range, so there are two rects', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend([
          point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15 }),
          point('2026-02-05T00:00:00', 14, { ref_low: 12, ref_high: 15 }),
          point('2026-04-05T00:00:00', 15, { ref_low: 13.5, ref_high: 17.5 }),
        ])}
      />
    );
    const rects = bandRects(container);
    expect(rects).toHaveLength(2);
    // Jan 5 -> Feb 5 is 31 days and Feb 5 -> Apr 5 is 59 days: the step is at day 31 + 59/2 of the 90
    const step = LEFT + ((31 + 59 / 2) / 90) * (RIGHT - LEFT);
    expect(rects[0].x).toBeCloseTo(LEFT, 6);
    expect(rects[0].x + rects[0].width).toBeCloseTo(step, 6);
    expect(rects[1].x).toBeCloseTo(step, 6);
  });
});

describe('HC-TSB-004 nothing differs: the markup is today\'s', () => {
  function equalToSeries(): TrendData {
    return trend([
      point('2026-01-05T00:00:00', 13.0, { ref_low: 13.5, ref_high: 17.5 }),
      point('2026-02-10T00:00:00', 15.0, { ref_low: 13.5, ref_high: 17.5 }),
      point('2026-04-20T00:00:00', 18.0, { ref_low: 13.5, ref_high: 17.5, flag: 'H' }),
    ]);
  }
  function noOwnRange(): TrendData {
    return trend([
      point('2026-01-05T00:00:00', 13.0),
      point('2026-02-10T00:00:00', 15.0),
      point('2026-04-20T00:00:00', 18.0, { flag: 'H' }),
    ]);
  }

  it('HC-TSB-004: every own range equals the series pair', () => {
    const { container } = render(<RangeRibbon trend={equalToSeries()} />);
    expect(container.innerHTML).toBe(fixture.allOwnEqualSeries);
    expect(bandRects(container)).toHaveLength(1);
  });

  it('HC-TSB-004: no point carries an own range', () => {
    const { container } = render(<RangeRibbon trend={noOwnRange()} />);
    expect(container.innerHTML).toBe(fixture.noOwnRange);
    expect(bandRects(container)).toHaveLength(1);
  });
});

describe('HC-TSB-005 a point with no own range gets the series band', () => {
  const data = trend([
    point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15 }),
    point('2026-03-05T00:00:00', 15),
  ]);

  it('HC-TSB-005: the second slice is the series band, and the figcaption says which range it is', () => {
    const { container } = render(<RangeRibbon trend={data} />);
    const rects = bandRects(container);
    expect(rects).toHaveLength(2);
    const y = yOfDomain([13, 15, 12, 15, 13.5, 17.5]);
    const series = bandOf(y, 13.5, 17.5);
    expect(rects[1].y).toBeCloseTo(series.y, 6);
    expect(rects[1].height).toBeCloseTo(series.height, 6);
    expect(figcaption(container)).toBe(
      `${STEPPED_CAPTION} For a report with no range, the chart uses 13.5-17.5 g/dL.`
    );
  });

  it('HC-TSB-005: no fallback sentence when every report prints a range', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend([
          point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15 }),
          point('2026-03-05T00:00:00', 15, { ref_low: 13.5, ref_high: 17.5 }),
        ])}
      />
    );
    expect(figcaption(container)).not.toContain('For a report with no range');
  });
});

describe('HC-TSB-006 a one-bound slice draws an edge and no fill', () => {
  it('HC-TSB-006: the report with only an upper limit has a high edge over its slice and no rect', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend([
          point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15 }),
          point('2026-03-05T00:00:00', 14, { ref_low: null, ref_high: 17.5 }),
        ])}
      />
    );
    const rects = bandRects(container);
    expect(rects).toHaveLength(1);
    expect(rects[0].x + rects[0].width).toBeCloseTo((LEFT + RIGHT) / 2, 6);
    const lines = edges(container);
    const second = lines.filter((e) => e.x1 >= (LEFT + RIGHT) / 2 - 1e-6);
    expect(second.map((e) => e.kind)).toEqual(['high']);
    expect(second[0].x2).toBeCloseTo(RIGHT, 6);
    const first = lines.filter((e) => e.x1 < (LEFT + RIGHT) / 2 - 1e-6).map((e) => e.kind).sort();
    expect(first).toEqual(['high', 'low']);
  });
});

describe('HC-TSB-007 same-date points with different ranges leave no band', () => {
  it('HC-TSB-007: the slice of the conflicting date has no rect and no edge', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend([
          point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15, doc_id: 'a' }),
          point('2026-01-05T00:00:00', 14, { ref_low: 13, ref_high: 16, doc_id: 'b' }),
          point('2026-03-05T00:00:00', 15, { ref_low: 13.5, ref_high: 17.5 }),
        ])}
      />
    );
    const mid = (LEFT + RIGHT) / 2;
    const rects = bandRects(container);
    expect(rects).toHaveLength(1);
    expect(rects[0].x).toBeCloseTo(mid, 6);
    expect(rects[0].x + rects[0].width).toBeCloseTo(RIGHT, 6);
    expect(edges(container).every((e) => e.x1 >= mid - 1e-6)).toBe(true);
    expect(figcaption(container)).toBe(STEPPED_CAPTION);
  });

  it('HC-TSB-007: same-date points that agree keep their band', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend([
          point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15, doc_id: 'a' }),
          point('2026-01-05T00:00:00', 14, { ref_low: 12, ref_high: 15, doc_id: 'b' }),
          point('2026-03-05T00:00:00', 15, { ref_low: 13.5, ref_high: 17.5 }),
        ])}
      />
    );
    expect(bandRects(container)).toHaveLength(2);
  });
});

describe('HC-TSB-008 a single point with its own range', () => {
  const data = trend([point('2026-01-05T00:00:00', 18, { ref_low: 12, ref_high: 17 })]);

  it('HC-TSB-008: one full-width band at its own range', () => {
    const { container } = render(<RangeRibbon trend={data} />);
    const rects = bandRects(container);
    expect(rects).toHaveLength(1);
    expect(rects[0].x).toBeCloseTo(LEFT, 6);
    expect(rects[0].width).toBeCloseTo(RIGHT - LEFT, 6);
    const y = yOfDomain([18, 12, 17]);
    const own = bandOf(y, 12, 17);
    expect(rects[0].y).toBeCloseTo(own.y, 6);
    expect(rects[0].height).toBeCloseTo(own.height, 6);
  });

  it('HC-TSB-008: the figcaption is the range caption with its numbers, and there is no second caption', () => {
    const { container } = render(<RangeRibbon trend={data} />);
    expect(figcaption(container)).toBe('Reference range used for this chart: 12-17 g/dL');
    expect(container.querySelector('[data-different-ranges]')).toBeNull();
    expect(container.textContent).not.toContain('Your reports show different ranges');
    expect(container.textContent).not.toContain(STEPPED_CAPTION);
  });
});

describe('HC-TSB-009 hideUnverified builds the slices from visible points only', () => {
  const data = trend([
    point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15 }),
    point('2026-02-05T00:00:00', 14, { ref_low: 10, ref_high: 20, user_verified: false }),
    point('2026-03-05T00:00:00', 15, { ref_low: 13.5, ref_high: 17.5 }),
  ]);

  it('HC-TSB-009: two slices that meet halfway between the two visible dots, none for the hidden range', () => {
    const { container } = render(<RangeRibbon trend={data} hideUnverified />);
    expect(dotXs(container)).toHaveLength(2);
    const rects = bandRects(container);
    expect(rects).toHaveLength(2);
    expect(rects[0].x + rects[0].width).toBeCloseTo((LEFT + RIGHT) / 2, 6);
    const y = yOfDomain([13, 15, 12, 15, 13.5, 17.5]);
    expect(rects[0].y).toBeCloseTo(bandOf(y, 12, 15).y, 6);
  });

  it('HC-TSB-009: without hiding, the third range gets its own slice', () => {
    const { container } = render(<RangeRibbon trend={data} />);
    expect(bandRects(container)).toHaveLength(3);
  });
});

describe('HC-TSB-010 every drawn bound lies inside the plot', () => {
  it('HC-TSB-010: wide and narrow own ranges around values near the middle', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend(
          [
            point('2026-01-05T00:00:00', 14, { ref_low: 2, ref_high: 40 }),
            point('2026-02-05T00:00:00', 14.5, { ref_low: 14, ref_high: 15 }),
            point('2026-03-05T00:00:00', 15, { ref_low: null, ref_high: 60 }),
            point('2026-04-05T00:00:00', 14, { ref_low: 1, ref_high: null }),
            point('2026-05-05T00:00:00', 14),
          ],
          { ref_low: 13, ref_high: 16 }
        )}
      />
    );
    const rects = bandRects(container);
    expect(rects.length).toBeGreaterThan(1);
    for (const r of rects) {
      expect(r.y).toBeGreaterThanOrEqual(TOP - 1e-6);
      expect(r.y + r.height).toBeLessThanOrEqual(BOTTOM + 1e-6);
      expect(r.x).toBeGreaterThanOrEqual(LEFT - 1e-6);
      expect(r.x + r.width).toBeLessThanOrEqual(RIGHT + 1e-6);
    }
    const lines = edges(container);
    expect(lines.length).toBeGreaterThan(0);
    for (const e of lines) {
      expect(e.y).toBeGreaterThanOrEqual(TOP - 1e-6);
      expect(e.y).toBeLessThanOrEqual(BOTTOM + 1e-6);
    }
  });
});

describe('HC-TSB-011 the exported SVG', () => {
  // Distinct numbers that no coordinate in the drawing can equal, so an exact match means a range leaked.
  const data = trend(
    [
      point('2026-01-05T00:00:00', 13, { ref_low: 11.25, ref_high: 15.75 }),
      point('2026-03-05T00:00:00', 15, { ref_low: 13.75, ref_high: 18.25 }),
    ],
    { ref_low: 12.5, ref_high: 17.25 }
  );
  const LEAKS = ['11.25', '15.75', '13.75', '18.25', '12.5', '17.25'];

  it('HC-TSB-011: holds both stepped rects, no range number in an attribute, no aria, data-side or var(', () => {
    const { container } = render(<RangeRibbon trend={data} />);
    const svg = container.querySelector('svg') as SVGSVGElement;
    const out = serializeRangeRibbonSvg(svg);
    const doc = new DOMParser().parseFromString(out, 'image/svg+xml');
    expect(doc.querySelector('parsererror')).toBeNull();
    expect(doc.querySelectorAll('rect[data-band]')).toHaveLength(2);
    expect(out).not.toContain('aria-label');
    expect(out).not.toContain('aria-valuetext');
    expect(out).not.toContain('data-side');
    expect(out).not.toContain('var(');
    for (const el of Array.from(doc.querySelectorAll('*'))) {
      for (const attr of Array.from(el.attributes)) {
        const tokens = attr.value.split(/[^0-9.]+/).filter((t) => t !== '');
        for (const leak of LEAKS) expect(tokens).not.toContain(leak);
      }
    }
  });

  it('HC-TSB-011: the only data attributes on the band are data-band and data-band-edge', () => {
    const { container } = render(<RangeRibbon trend={data} />);
    for (const el of Array.from(container.querySelectorAll('rect[data-band], line[data-band-edge]'))) {
      const names = Array.from(el.attributes)
        .map((a) => a.name)
        .filter((n) => n.startsWith('data-'))
        .filter((n) => n !== 'data-band' && n !== 'data-band-edge' && n !== 'data-slice');
      expect(names).toEqual([]);
    }
  });
});

describe('HC-TSB-012 edges are horizontal and the words are plain', () => {
  it('HC-TSB-012: y1 equals y2 on every edge, with no connector between slices', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend([
          point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15 }),
          point('2026-02-05T00:00:00', 14, { ref_low: 13, ref_high: 16 }),
          point('2026-03-05T00:00:00', 15, { ref_low: 13.5, ref_high: 17.5 }),
        ])}
      />
    );
    const lines = Array.from(container.querySelectorAll('line[data-band-edge]'));
    expect(lines.length).toBe(6);
    for (const el of lines) expect(el.getAttribute('y1')).toBe(el.getAttribute('y2'));
  });

  it('HC-TSB-012: the stepped captions hold none of normal, abnormal, diagnos', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend([
          point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15 }),
          point('2026-03-05T00:00:00', 15),
        ])}
      />
    );
    const words = `${figcaption(container)} ${container.querySelector('[data-different-ranges]')?.textContent ?? ''}`;
    expect(words).toContain('For a report with no range');
    expect(words).toContain('changes halfway');
    expect(words).not.toMatch(/normal|abnormal|diagnos/i);
  });
});

describe('HC-TSB-013 only same-date conflicting ranges', () => {
  it('HC-TSB-013: only same-date conflicting ranges draw no band and use the stepped captions', () => {
    const { container } = render(
      <RangeRibbon
        trend={trend([
          point('2026-01-05T00:00:00', 13, { ref_low: 12, ref_high: 15, doc_id: 'a' }),
          point('2026-01-05T00:00:00', 14, { ref_low: 13, ref_high: 16, doc_id: 'b' }),
        ])}
      />
    );
    expect(container.querySelectorAll('rect[data-band]')).toHaveLength(0);
    expect(container.querySelectorAll('[data-band-edge]')).toHaveLength(0);
    expect(figcaption(container)).toBe(STEPPED_CAPTION);
    const different = container.querySelectorAll('[data-different-ranges]');
    expect(different).toHaveLength(1);
    expect(different[0].textContent).toBe(DIFFERENT_CAPTION);
  });
});
