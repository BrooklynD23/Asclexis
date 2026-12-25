import { useId } from 'react';
import { dateParts, longDate, monotonePath, newestFirst, PLACE_WORDS, rangePlace, shortDate } from '../lab';
import type { Measurement } from '../types';
import { useBox } from './useBox';

interface Props {
  name: string;
  readings: Measurement[];
  /** Readings stricter safety mode keeps off the chart. */
  leftOut: number;
  activeId: string | null;
  onHover: (id: string | null) => void;
  onOpen: (id: string) => void;
}

const MARGIN = { top: 32, right: 34, bottom: 50, left: 0 };
const INSET = 34;
const LABEL_ROOM = 52;

/**
 * Made to be read without knowing charts. Every point carries its own number and date, so there is no scale to look up,
 * and the shaded area is named where it is drawn. Time runs left to right.
 */
export function BiomarkerTrendChart({ name, readings, leftOut, activeId, onHover, onOpen }: Props) {
  const id = useId();
  const [ref, { width, height }] = useBox<HTMLDivElement>();
  const points = [...readings].sort(newestFirst).reverse();
  const latest = points[points.length - 1];
  const { low, high } = latest ?? {};

  const values = [...points.map((point) => point.value), ...[low, high].filter((edge) => edge != null)];
  const [min, max] = [Math.min(...values), Math.max(...values)];
  // Room under the lowest mark, and above a range that has no upper end.
  const span = max - min || 1;
  const [floor, ceiling] = [min - span * 0.08, high == null ? max + span * 0.25 : max];
  const [plotRight, plotBottom] = [width - MARGIN.right, height - MARGIN.bottom];
  const y = (value: number) => plotBottom - ((value - floor) / (ceiling - floor)) * (plotBottom - MARGIN.top);

  const times = points.map((point) => dateParts(point.date).time);
  const [start, end] = [times[0] ?? 0, times[times.length - 1] ?? 0];
  const reach = plotRight - MARGIN.left - INSET * 2;
  const x = (time: number) =>
    end === start ? (MARGIN.left + plotRight) / 2 : MARGIN.left + INSET + ((time - start) / (end - start)) * reach;

  const drawn = points.map((point, index) => ({ ...point, x: x(times[index]!), y: y(point.value) }));
  const active = drawn.find((point) => point.id === activeId) ?? drawn[drawn.length - 1];
  // Counting back from the latest, a point is labelled when its words have room. The rest are labelled when active.
  const labelled = new Set<string>();
  let lastX = Infinity;
  for (const point of [...drawn].reverse()) {
    if (lastX - point.x < LABEL_ROOM) continue;
    labelled.add(point.id);
    lastX = point.x;
  }
  const line = monotonePath(drawn);
  const [bandTop, bandBottom] = [high != null ? y(high) : MARGIN.top, low != null ? y(low) : plotBottom];
  const target = Math.max(24, Math.min(64, drawn.length > 1 ? reach / (drawn.length - 1) : 64));

  return (
    <section className="trend" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>{name} over time</h2>
      <div className="trend-plot" ref={ref}>
        {width > 0 && active && (
          <>
            <svg width={width} height={height} aria-hidden="true">
              <defs>
                <radialGradient id={`${id}-light`}>
                  <stop offset="0" className="light-core" />
                  <stop offset="0.65" className="light-edge" />
                </radialGradient>
                <linearGradient id={`${id}-area`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0" className="area-core" />
                  <stop offset="1" className="light-edge" />
                </linearGradient>
              </defs>
              {(low != null || high != null) && (
                <>
                  <rect className="band" data-band x={MARGIN.left} width={plotRight - MARGIN.left} y={bandTop} height={bandBottom - bandTop} />
                  <text className="band-name" x={MARGIN.left + 12} y={bandBottom - 11}>
                    Your report's range
                  </text>
                </>
              )}
              {[high, low].map(
                (edge) =>
                  edge != null && (
                    <g key={edge}>
                      <line className="band-edge" x1={MARGIN.left} x2={plotRight} y1={y(edge)} y2={y(edge)} />
                      <text className="band-label" x={plotRight + 7} y={y(edge) + 5}>
                        {edge}
                      </text>
                    </g>
                  ),
              )}
              {drawn.length > 1 && (
                <path d={`${line}L${drawn[drawn.length - 1]!.x},${plotBottom}L${drawn[0]!.x},${plotBottom}Z`} fill={`url(#${id}-area)`} />
              )}
              {drawn.map((point) => (
                <line key={point.id} className="drop" x1={point.x} x2={point.x} y1={point.y} y2={plotBottom} />
              ))}
              <line className="base" x1={MARGIN.left} x2={plotRight} y1={plotBottom} y2={plotBottom} />
              <path className="line" d={line} />
              <circle cx={active.x} cy={active.y} r="30" fill={`url(#${id}-light)`} />
              {drawn.map((point) => {
                const current = point.id === active.id;
                const isLatest = point.id === latest?.id;
                return (
                  <g key={point.id} className={current ? 'node is-active' : 'node'}>
                    {current && <circle className="node-ring" cx={point.x} cy={point.y} r="11" />}
                    <circle className={point.checked ? 'dot' : 'dot is-open'} data-marker cx={point.x} cy={point.y} r="6" />
                    {(labelled.has(point.id) || current) && (
                      <>
                        <text className="node-value" x={point.x} y={point.y - 17} textAnchor="middle">
                          {point.value}
                        </text>
                        <text className="node-date" x={point.x} y={plotBottom + 21} textAnchor="middle">
                          {shortDate(point.date)}
                        </text>
                      </>
                    )}
                    {isLatest && (
                      <text className="node-latest" x={point.x} y={plotBottom + 40} textAnchor="middle">
                        Latest
                      </text>
                    )}
                  </g>
                );
              })}
            </svg>
            {drawn.map((point) => (
              <button
                key={point.id}
                type="button"
                className="node-button"
                style={{ left: point.x - target / 2, top: point.y - 24, width: target }}
                aria-label={`${longDate(point.date)}, ${point.value} ${point.unit}, ${PLACE_WORDS[rangePlace(point)]}. Show details`}
                onMouseEnter={() => onHover(point.id)}
                onMouseLeave={() => onHover(null)}
                onFocus={() => onHover(point.id)}
                onBlur={() => onHover(null)}
                onClick={() => onOpen(point.id)}
              />
            ))}
          </>
        )}
      </div>
      <ul className="legend">
        <li>
          <i className="key-dot" />
          Checked by you
        </li>
        <li>
          <i className="key-dot is-open" />
          Not yet checked
        </li>
        {leftOut > 0 && (
          <li>
            {leftOut === 1 ? '1 unchecked value is' : `${leftOut} unchecked values are`} left out by stricter safety mode
          </li>
        )}
      </ul>
    </section>
  );
}
