import { useState } from 'react';
import { Dialog } from '../components/Dialog';
import { Page } from '../components/Page';
import { RangeBadge } from '../components/RangeBadge';
import { longDate, newestFirst, rangePlace, rangeWords } from '../lab';
import type { Biomarker, Measurement, SaveState } from '../types';

interface Props {
  biomarkers: Biomarker[];
  measurements: Measurement[];
  saves: Record<string, SaveState>;
  onCheck: (ids: string[], checked: boolean) => void;
}

export function Review({ biomarkers, measurements, saves, onCheck }: Props) {
  const [confirming, setConfirming] = useState(false);
  const waiting = measurements.filter((item) => !item.checked).sort(newestFirst);
  const outside = waiting.filter((item) => ['above', 'below'].includes(rangePlace(item))).length;
  const count = waiting.length === 1 ? '1 value' : `${waiting.length} values`;

  if (waiting.length === 0) {
    return (
      <Page title="Review values">
        <section className="panel lead">
          <h2>Every value is checked</h2>
          <p>You can undo a check from its card in Results.</p>
          <a className="button is-primary" href="#results">
            See results
          </a>
        </section>
      </Page>
    );
  }
  return (
    <Page
      title="Review values"
      action={
        <button type="button" className="button" onClick={() => setConfirming(true)}>
          Mark all checked
        </button>
      }
    >
      <ul className="rows review">
        {waiting.map((item) => (
          <li key={item.id}>
            <h2 className="row-name">{biomarkers.find((marker) => marker.id === item.biomarkerId)?.name}</h2>
            <span className="row-value">
              <span className="value">{item.value}</span> <span className="unit">{item.unit}</span>
            </span>
            <p className="row-meta">
              {longDate(item.date)}
              <br />
              Compare with {item.document}, page {item.page}
              <br />
              Report's range: {rangeWords(item)}
            </p>
            <RangeBadge place={rangePlace(item)} />
            <button
              type="button"
              className="button is-primary"
              aria-disabled={saves[item.id] === 'saving' || undefined}
              onClick={() => saves[item.id] !== 'saving' && onCheck([item.id], true)}
            >
              {saves[item.id] === 'saving' ? 'Saving' : 'Mark checked'}
            </button>
            {saves[item.id] === 'failed' && (
              <p className="save-error" role="alert">
                Not saved. This value is still not checked. Try again.
              </p>
            )}
          </li>
        ))}
      </ul>
      {confirming && (
        <Dialog title={`Mark ${count} as checked?`} onClose={() => setConfirming(false)}>
          <p>
            {outside > 0 && `${outside === 1 ? '1 is' : `${outside} are`} outside the report's range. `}
            Each one will say "Checked by you". Only do this if you compared them with your reports.
          </p>
          <div className="dialog-actions">
            <form method="dialog">
              <button className="button">Go back and check</button>
            </form>
            <button
              type="button"
              className="button is-primary"
              onClick={() => {
                onCheck(waiting.map((item) => item.id), true);
                setConfirming(false);
              }}
            >
              Mark {count} checked
            </button>
          </div>
        </Dialog>
      )}
    </Page>
  );
}
