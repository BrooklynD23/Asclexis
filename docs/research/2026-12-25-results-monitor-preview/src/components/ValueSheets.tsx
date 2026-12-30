import { useState } from 'react';
import { longDate, rangeWords } from '../lab';
import { useNames, useStore } from '../store';
import type { Measurement } from '../types';
import { Field, SaveDialog } from './controls';
import { Dialog } from './Dialog';

/** The page a number came from, with its line marked, so a person can compare the two. */
export function SourceSheet({ reading }: { reading: Measurement }) {
  const { measurements, biomarkers, check, setSheet, saves } = useStore();
  const names = useNames();
  const lines = measurements.filter((item) => item.document === reading.document && item.page === reading.page);
  const close = () => setSheet(null);
  return (
    <Dialog title="Does it match your report?" onClose={close} wide>
      <p>
        The app read <strong>{reading.value} {reading.unit}</strong> for {names(reading.biomarkerId).toLowerCase()} on{' '}
        {reading.document}, page {reading.page}. Compare it with the marked line.
      </p>
      <figure className="paper">
        <figcaption>
          {reading.document}, page {reading.page}. Drawn from sample data. The app shows your real page here.
        </figcaption>
        <table>
          <thead>
            <tr>
              <th>Test</th>
              <th>Result</th>
              <th>Range</th>
            </tr>
          </thead>
          <tbody>
            {lines.map((line) => {
              const marker = biomarkers.find((item) => item.id === line.biomarkerId);
              return (
                <tr key={line.id} className={line.id === reading.id ? 'is-marked' : undefined}>
                  <td>{marker?.reportName ?? marker?.name}</td>
                  <td>
                    {line.printedAs ?? `${line.value} ${line.unit}`} {line.printedFlag}
                  </td>
                  <td>{rangeWords(line)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </figure>
      {reading.printedAs && <p>Your report prints {reading.printedAs}. The app converted it to {reading.unit}.</p>}
      {saves[reading.id] === 'failed' && (
        <p className="save-error" role="alert">
          Not saved. This value is still not checked. Try again.
        </p>
      )}
      <div className="dialog-actions">
        <button type="button" className="button" onClick={() => setSheet({ kind: 'edit', id: reading.id })}>
          Correct it
        </button>
        {reading.checked ? (
          <button type="button" className="button is-primary" onClick={close}>
            It matches
          </button>
        ) : (
          <button type="button" className="button is-primary" onClick={() => void check([reading.id], true)}>
            {saves[reading.id] === 'saving' ? 'Saving' : 'It matches, mark as checked'}
          </button>
        )}
      </div>
    </Dialog>
  );
}

const asNumber = (text: string) => (text.trim() === '' ? undefined : Number(text));

export function EditSheet({ reading }: { reading: Measurement }) {
  const { correct, setSheet } = useStore();
  const names = useNames();
  const [form, setForm] = useState({
    value: String(reading.value),
    unit: reading.unit,
    low: reading.low == null ? '' : String(reading.low),
    high: reading.high == null ? '' : String(reading.high),
    date: reading.date ?? '',
  });
  const set = (key: keyof typeof form) => (event: { target: { value: string } }) => setForm({ ...form, [key]: event.target.value });
  const [value, low, high] = [asNumber(form.value), asNumber(form.low), asNumber(form.high)];
  const problem =
    value == null || Number.isNaN(value)
      ? 'Type the number as it is on your report.'
      : Number.isNaN(low) || Number.isNaN(high)
        ? 'The range needs numbers, or leave it empty.'
        : low != null && high != null && low > high
          ? 'The low end of the range is above the high end.'
          : null;
  return (
    <SaveDialog
      title={`Correct ${names(reading.biomarkerId).toLowerCase()}`}
      action="Save and mark checked"
      failure="The old value is unchanged."
      ready={!problem}
      onSave={() => correct(reading.id, { value: value!, unit: form.unit, low, high, date: form.date || undefined })}
      onClose={() => setSheet(null)}
    >
      <p>
        From {reading.document}, page {reading.page}. {longDate(reading.date)}.
      </p>
      <div className="pair">
        <Field label="Number">
          <input className="input" inputMode="decimal" value={form.value} onChange={set('value')} />
        </Field>
        <Field label="Unit">
          <input className="input" value={form.unit} onChange={set('unit')} />
        </Field>
        <Field label="Range, low end">
          <input className="input" inputMode="decimal" value={form.low} onChange={set('low')} />
        </Field>
        <Field label="Range, high end">
          <input className="input" inputMode="decimal" value={form.high} onChange={set('high')} />
        </Field>
      </div>
      <Field label="Date of the test">
        <input className="input" type="date" value={form.date} onChange={set('date')} />
      </Field>
      {problem && <p role="status">{problem}</p>}
    </SaveDialog>
  );
}

/** Adds one thing to a board from wherever the reader found it. */
export function PinSheet({ label }: { label: string }) {
  const { pinboards, setPinboards, setSheet, save } = useStore();
  const [board, setBoard] = useState(pinboards[0]?.id ?? '');
  const target = pinboards.find((item) => item.id === board);
  return (
    <SaveDialog
      title="Add to a pinboard"
      action="Add"
      failure="Nothing was pinned."
      ready={!!target}
      onClose={() => setSheet(null)}
      onSave={() =>
        save(
          () => setPinboards((old) => old.map((item) => (item.id === board && !item.items.includes(label) ? { ...item, items: [...item.items, label] } : item))),
          `Pinned to ${target?.name}.`,
        )
      }
    >
      <p>{label}</p>
      {target ? (
        <Field label="Pinboard">
          <select className="input" value={board} onChange={(event) => setBoard(event.target.value)}>
            {pinboards.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </Field>
      ) : (
        <p>
          You have no pinboards yet. <a href="#pinboards">Create one</a>
        </p>
      )}
    </SaveDialog>
  );
}
