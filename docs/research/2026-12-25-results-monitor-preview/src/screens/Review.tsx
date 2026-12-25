import { useState } from 'react';
import { Field } from '../components/controls';
import { Dialog } from '../components/Dialog';
import { Page } from '../components/Page';
import { RangeBadge } from '../components/RangeBadge';
import { count, flagDisagrees, longDate, newestFirst, rangePlace, rangeWords } from '../lab';
import { useNames, useStore } from '../store';
import { NeedsAttention } from './Documents';

export function Review() {
  const { measurements, documents, saves, check, setSheet } = useStore();
  const names = useNames();
  const [confirming, setConfirming] = useState(false);
  const [only, setOnly] = useState('');
  const everything = measurements.filter((item) => !item.checked).sort(newestFirst);
  const waiting = only ? everything.filter((item) => item.document === only) : everything;
  const outside = waiting.filter((item) => ['above', 'below'].includes(rangePlace(item))).length;
  const amount = count(waiting.length, 'value');

  return (
    <Page
      title="Review values"
      lead="Compare each number with your report. Checked numbers can be explained and put in your doctor summary."
      action={
        waiting.length > 1 && (
          <button type="button" className="button" onClick={() => setConfirming(true)}>
            Mark all checked
          </button>
        )
      }
    >
      <Field label="Show values from">
        <select className="input" value={only} onChange={(event) => setOnly(event.target.value)}>
          <option value="">All documents</option>
          {documents.filter((item) => item.status === 'ready').map((item) => (
            <option key={item.id}>{item.name}</option>
          ))}
        </select>
      </Field>
      {waiting.length === 0 ? (
        <section className="panel lead">
          <h2>{only ? 'Nothing to check here' : 'Every value is checked'}</h2>
          <p>
            {only && everything.length > 0
              ? `${count(everything.length, 'value')} from other documents still to check.`
              : 'You can undo a check, or correct a number, from its card in Results.'}
          </p>
          <a className="button is-primary" href="#results">
            See results
          </a>
        </section>
      ) : (
        <ul className="rows review">
          {waiting.map((item) => (
            <li key={item.id}>
              <h2 className="row-name">{names(item.biomarkerId)}</h2>
              <span className="row-value">
                <span className="value">{item.value}</span> <span className="unit">{item.unit}</span>
              </span>
              <p className="row-meta">
                {longDate(item.date)}
                <br />
                Report's range: {rangeWords(item)}
                {item.readingClarity !== 'High' && (
                  <>
                    <br />
                    <strong>This was hard to read. Look closely.</strong>
                  </>
                )}
                {flagDisagrees(item) && (
                  <>
                    <br />
                    The report's mark and its range disagree.
                  </>
                )}
              </p>
              <RangeBadge place={rangePlace(item)} />
              <div className="actions">
                <button type="button" className="button is-primary" onClick={() => setSheet({ kind: 'source', id: item.id })}>
                  Compare with report
                </button>
                <button type="button" className="button" onClick={() => setSheet({ kind: 'edit', id: item.id })}>
                  Correct it
                </button>
                <button
                  type="button"
                  className="button"
                  aria-disabled={saves[item.id] === 'saving' || undefined}
                  onClick={() => saves[item.id] !== 'saving' && void check([item.id], true)}
                >
                  {saves[item.id] === 'saving' ? 'Saving' : 'Mark checked'}
                </button>
              </div>
              {saves[item.id] === 'failed' && (
                <p className="save-error" role="alert">
                  Not saved. This value is still not checked. Try again.
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
      <NeedsAttention />
      {confirming && (
        <Dialog title={`Mark ${amount} as checked?`} onClose={() => setConfirming(false)}>
          <p>
            {outside > 0 && `${outside === 1 ? '1 is' : `${outside} are`} outside the report's range. `}
            Each one will say "Checked by you". Only do this if you compared them with your reports.
          </p>
          <div className="dialog-actions">
            <button type="button" className="button" onClick={() => setConfirming(false)}>
              Go back and check
            </button>
            <button
              type="button"
              className="button is-primary"
              onClick={() => {
                void check(waiting.map((item) => item.id), true);
                setConfirming(false);
              }}
            >
              Mark {amount} checked
            </button>
          </div>
        </Dialog>
      )}
    </Page>
  );
}
