import { useEffect, useRef } from 'react';
import { flagDisagrees, longDate, newestFirst, rangePlace, rangeWords } from '../lab';
import type { Measurement, SaveState } from '../types';
import { Icon } from './Icon';
import { RangeBadge } from './RangeBadge';

interface Props {
  readings: Measurement[];
  openId: string | null;
  hoverId: string | null;
  /** Set when the chart asked for the card, so the list scrolls to it. */
  revealId: string | null;
  saves: Record<string, SaveState>;
  onOpen: (id: string | null) => void;
  onHover: (id: string | null) => void;
  onCheck: (id: string, checked: boolean) => void;
  onSource: (id: string) => void;
}

export function MeasurementInspector({ readings, openId, hoverId, revealId, saves, onOpen, onHover, onCheck, onSource }: Props) {
  return (
    <section className="inspector" aria-labelledby="inspector-title">
      <header>
        <h2 id="inspector-title">All measurements</h2>
        <p>{readings.length > 0 ? 'Newest first. Check each number against your report.' : 'Nothing to list yet.'}</p>
      </header>
      <ul>
        {[...readings].sort(newestFirst).map((reading) => (
          <MeasurementCard
            key={reading.id}
            reading={reading}
            open={openId === reading.id}
            lit={hoverId === reading.id}
            reveal={revealId === reading.id}
            save={saves[reading.id] ?? 'idle'}
            onOpen={onOpen}
            onHover={onHover}
            onCheck={onCheck}
            onSource={onSource}
          />
        ))}
      </ul>
    </section>
  );
}

interface CardProps extends Pick<Props, 'onOpen' | 'onHover' | 'onCheck' | 'onSource'> {
  reading: Measurement;
  open: boolean;
  lit: boolean;
  reveal: boolean;
  save: SaveState;
}

function MeasurementCard({ reading, open, lit, reveal, save, onOpen, onHover, onCheck, onSource }: CardProps) {
  const ref = useRef<HTMLLIElement>(null);
  const detailsId = `details-${reading.id}`;

  useEffect(() => {
    if (!reveal) return;
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    ref.current?.scrollIntoView({ block: 'nearest', behavior: still ? 'auto' : 'smooth' });
  }, [reveal]);

  return (
    <li
      ref={ref}
      className={`measure${open ? ' is-open' : ''}${lit ? ' is-lit' : ''}`}
      onMouseEnter={() => onHover(reading.id)}
      onMouseLeave={() => onHover(null)}
    >
      <button
        type="button"
        className="measure-head"
        aria-expanded={open}
        aria-controls={detailsId}
        onClick={() => onOpen(open ? null : reading.id)}
        onFocus={() => onHover(reading.id)}
        onBlur={() => onHover(null)}
      >
        <span className="measure-date">{longDate(reading.date)}</span>
        <span className="measure-chevron">
          <Icon name="chevron" size={16} />
        </span>
        <span className="measure-value">
          <span className="value">{reading.value}</span> <span className="unit">{reading.unit}</span>
        </span>
        <RangeBadge place={rangePlace(reading)} />
      </button>

      {reading.checked ? (
        <p className="check-state is-checked">
          <Icon name="check" size={15} />
          Checked by you
        </p>
      ) : (
        <button
          type="button"
          className="check-state"
          aria-disabled={save === 'saving' || undefined}
          onClick={() => save !== 'saving' && onCheck(reading.id, true)}
        >
          <Icon name="open" size={15} />
          {save === 'saving' ? 'Saving' : 'Not yet checked'}
          {save !== 'saving' && <span className="check-action">Mark checked</span>}
        </button>
      )}
      {save === 'failed' && (
        <p className="save-error" role="alert">
          {reading.checked ? 'Not saved. This value is still marked as checked.' : 'Not saved. This value is still not checked.'}{' '}
          Try again.
        </p>
      )}

      <div className="measure-details" id={detailsId} hidden={!open}>
        <dl>
          <div>
            <dt>Report's range</dt>
            <dd>{rangeWords(reading)}</dd>
          </div>
          <div>
            <dt>Mark on the report</dt>
            <dd>{reading.printedFlag ? { H: 'H (high)', L: 'L (low)' }[reading.printedFlag] : 'None printed'}</dd>
          </div>
          {reading.printedAs && (
            <div>
              <dt>Printed as</dt>
              <dd>{reading.printedAs}</dd>
            </div>
          )}
          <div>
            <dt>Found in</dt>
            <dd>
              {reading.document}, page {reading.page}
            </dd>
          </div>
          <div>
            <dt>How clearly the app read it</dt>
            <dd>{reading.readingClarity}</dd>
          </div>
        </dl>
        {flagDisagrees(reading) && <p className="caution">The report's mark and its range disagree.</p>}
        <button type="button" className="button is-primary" onClick={() => onSource(reading.id)}>
          See it on the report
        </button>
        {reading.checked && (
          <button
            type="button"
            className="button"
            aria-disabled={save === 'saving' || undefined}
            onClick={() => save !== 'saving' && onCheck(reading.id, false)}
          >
            {save === 'saving' ? 'Saving' : 'Undo my check'}
          </button>
        )}
      </div>
    </li>
  );
}
