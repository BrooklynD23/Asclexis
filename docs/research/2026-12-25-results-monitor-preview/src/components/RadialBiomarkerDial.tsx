import { useId, useState } from 'react';
import { newestFirst } from '../lab';
import type { Biomarker, BiomarkerId, Measurement } from '../types';
import { useBox } from './useBox';

interface Props {
  biomarkers: Biomarker[];
  /** Readings of the selected test, which may be one that is not on the dial. */
  readings: Measurement[];
  selected: BiomarkerId;
  onSelect: (id: BiomarkerId) => void;
  allCount: number;
  onAll: () => void;
}

const GAP = 7;
const CORNER = 9;
const point = (radius: number, angle: number) => [radius * Math.sin(angle), -radius * Math.cos(angle)] as const;

/** One wedge with rounded corners and an even gap: the angular gap is wider at the inner edge so its sides run parallel. */
function wedgePath(outer: number, inner: number, from: number, to: number): string {
  const edge = (radius: number) => GAP / 2 / radius;
  const [oa, ob, ia, ib] = [from + edge(outer), to - edge(outer), from + edge(inner), to - edge(inner)];
  const along = (a: readonly [number, number], b: readonly [number, number]) => {
    const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
    return [a[0] + ((b[0] - a[0]) * CORNER) / length, a[1] + ((b[1] - a[1]) * CORNER) / length] as const;
  };
  const [OA, OB, IA, IB] = [point(outer, oa), point(outer, ob), point(inner, ia), point(inner, ib)];
  const p = (xy: readonly [number, number]) => `${xy[0].toFixed(2)},${xy[1].toFixed(2)}`;
  return [
    `M${p(point(outer, oa + CORNER / outer))}`,
    `A${outer},${outer} 0 0 1 ${p(point(outer, ob - CORNER / outer))}`,
    `Q${p(OB)} ${p(along(OB, IB))}`,
    `L${p(along(IB, OB))}`,
    `Q${p(IB)} ${p(point(inner, ib - CORNER / inner))}`,
    `A${inner},${inner} 0 0 0 ${p(point(inner, ia + CORNER / inner))}`,
    `Q${p(IA)} ${p(along(IA, OA))}`,
    `L${p(along(OA, IA))}`,
    `Q${p(OA)} ${p(point(outer, oa + CORNER / outer))}Z`,
  ].join('');
}

/** Long names wrap at spaces. Nothing is ever shortened with dots. */
function labelLines(label: string): string[] {
  const lines: string[] = [];
  for (const word of label.split(' ')) {
    const last = lines[lines.length - 1];
    if (last && `${last} ${word}`.length <= 11) lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  return lines;
}

/** Where a wedge's label is centred. Beside the hub it rides a little high, where the wedge is at its widest. */
function labelCentre(outer: number, inner: number, angle: number): [number, number] {
  const [x, y] = point((outer + inner) / 2, angle);
  if (Math.abs(Math.sin(angle)) < 0.8) return [x, y];
  const high = -0.32 * outer;
  const from = Math.max(Math.sqrt(Math.max(inner ** 2 - high ** 2, 0)), -high * Math.tan(Math.PI / 5));
  return [(Math.sign(x) * (Math.sqrt(outer ** 2 - high ** 2) + from)) / 2, high];
}

/**
 * Chooses the test. Real radio inputs sit behind the drawing, so arrow keys, screen readers and form semantics come
 * from the browser. Labels stay upright: words bent around a ring are the slowest to read.
 */
export function RadialBiomarkerDial({ biomarkers, readings, selected, onSelect, allCount, onAll }: Props) {
  const id = useId();
  const [ref, { width }] = useBox<HTMLFieldSetElement>();
  const [focused, setFocused] = useState(false);
  const compact = window.matchMedia('(max-width: 599px)').matches;
  const size = Math.max(256, Math.min(width || 300, compact ? 260 : 304));
  const outer = size / 2 - 2;
  const inner = outer * 0.43;
  const step = (2 * Math.PI) / biomarkers.length;
  const [latest] = [...readings].sort(newestFirst);

  return (
    <fieldset className="dial" ref={ref}>
      <legend>Choose a test</legend>
      <div className="dial-face" style={{ width: size, height: size }}>
        {biomarkers.map((item) => (
          <label className="sr-only" key={item.id}>
            <input
              type="radio"
              name={`${id}-dial`}
              checked={item.id === selected}
              onChange={() => onSelect(item.id)}
              onFocus={(event) => setFocused(event.target.matches(':focus-visible'))}
              onBlur={() => setFocused(false)}
            />
            {item.dialLabel}
          </label>
        ))}
        <svg
          className={size < 290 ? 'is-small' : undefined}
          width={size}
          height={size}
          viewBox={`${-size / 2} ${-size / 2} ${size} ${size}`}
          aria-hidden="true"
        >
          {biomarkers.map((item, index) => {
            const active = item.id === selected;
            const angle = index * step;
            const wedge = wedgePath(outer, inner, angle - step / 2, angle + step / 2);
            const [x, y] = labelCentre(outer, inner, angle);
            const lines = labelLines(item.dialLabel);
            const top = y + 5 - (lines.length - 1) * 8 - (active ? 7 : 0);
            return (
              <g key={item.id} className={active ? 'wedge is-active' : 'wedge'} onClick={() => onSelect(item.id)}>
                <path className="wedge-base" d={wedge} />
                {active && (
                  <>
                    <radialGradient id={`${id}-light`} gradientUnits="userSpaceOnUse" cx={x} cy={y + 12} r={outer * 0.95}>
                      <stop offset="0" className="light-core" />
                      <stop offset="0.65" className="light-edge" />
                    </radialGradient>
                    <path className={focused ? 'wedge-lit is-focused' : 'wedge-lit'} fill={`url(#${id}-light)`} d={wedge} />
                    <circle className="wedge-mark" cx={x} cy={top + (lines.length - 1) * 16 + 15} r="3.5" />
                  </>
                )}
                <text textAnchor="middle">
                  {lines.map((line, row) => (
                    <tspan key={line} x={x} y={top + row * 16}>
                      {line}
                    </tspan>
                  ))}
                </text>
              </g>
            );
          })}
        </svg>
        <div className="dial-hub" style={{ width: inner * 2 - 10, height: inner * 2 - 10 }} aria-live="polite">
          {latest ? (
            <>
              <span className="value value-lg">{latest.value}</span>
              <span className="unit">{latest.unit}</span>
            </>
          ) : (
            <span className="dial-none">No results</span>
          )}
        </div>
      </div>
      <button type="button" className="link all-tests" onClick={onAll}>
        All {allCount} tests
      </button>
    </fieldset>
  );
}
