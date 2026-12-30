import { useState } from 'react';
import { Blank, Choice, Field, SaveDialog, SwitchRow } from '../components/controls';
import { Dialog } from '../components/Dialog';
import { Page } from '../components/Page';
import { count, longDate, newestFirst } from '../lab';
import { useNames, useStore } from '../store';
import type { Medication } from '../types';

const FREQUENCIES = ['Once daily', 'Twice daily', 'Every other day', 'Weekly', 'As needed', 'Custom'];
const SKIP_REASONS = ['Forgot', 'Side effects', 'Ran out', 'Felt unnecessary', 'Doctor advised', 'Other'];
const TABS = [['list', 'My medicines'], ['reminders', 'Reminders'], ['progress', 'Progress']] as const;
type Tab = (typeof TABS)[number][0];
/** Made-up month of doses for the progress figures. */
const TAKEN: Record<string, [number, number]> = { m1: [52, 56], m2: [55, 56], m3: [4, 4] };

export function Medications({ arg }: { arg?: string }) {
  const { medications, documents, setMedications, save, go } = useStore();
  const [tab, setTab] = useState<Tab>('list');
  const [logging, setLogging] = useState<Medication | null>(null);
  const [editing, setEditing] = useState<Medication | 'new' | null>(null);
  const [comparing, setComparing] = useState(false);
  const detail = medications.find((item) => item.id === arg);
  const put = (next: Medication, words: string) =>
    save(() => setMedications((old) => (old.some((item) => item.id === next.id) ? old.map((item) => (item.id === next.id ? next : item)) : [...old, next])), words);

  return (
    <Page
      title={detail ? detail.name : 'Medications'}
      action={
        !detail && (
          <button type="button" className="button" onClick={() => setEditing('new')}>
            Add medicine
          </button>
        )
      }
    >
      {detail ? (
        <Detail medicine={detail} onLog={() => setLogging(detail)} onEdit={() => setEditing(detail)} put={put} />
      ) : medications.length === 0 ? (
        <Blank title="No medicines yet">
          <p>Add one to log doses and get reminders.</p>
          <button type="button" className="button is-primary" onClick={() => setEditing('new')}>
            Add your first medicine
          </button>
        </Blank>
      ) : (
        <>
          <Choice label="Medication sections" options={TABS} value={tab} onChange={setTab} />
          {tab === 'list' && (
            <>
              <ul className="rows meds">
                {medications.map((item) => (
                  <li key={item.id}>
                    <h2 className="med-name">
                      <a href={`#medications/${item.id}`}>{item.name}</a>
                    </h2>
                    <button type="button" className="button is-primary" aria-label={`Log a dose of ${item.name}`} onClick={() => setLogging(item)}>
                      Log dose
                    </button>
                    <p className="row-meta">
                      {item.amount} {item.unit}, {item.frequency.toLowerCase()}
                      <br />
                      <span className="med-next">Next: {item.next}</span>
                      {item.doses[0] && (
                        <>
                          <br />
                          Last: {item.doses[0].kind}, {item.doses[0].when.toLowerCase()}
                        </>
                      )}
                    </p>
                  </li>
                ))}
              </ul>
              <div className="actions">
                <button type="button" className="button" onClick={() => setComparing(true)}>
                  Compare with a document
                </button>
              </div>
            </>
          )}
          {tab === 'reminders' && <Reminders put={put} />}
          {tab === 'progress' && <Progress />}
        </>
      )}
      {logging && <LogDose medicine={logging} put={put} onClose={() => setLogging(null)} />}
      {editing && (
        <MedicineForm
          medicine={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
          onSave={(next) => put(next, editing === 'new' ? `${next.name} added.` : `${next.name} updated.`)}
        />
      )}
      {comparing && (
        <Compare
          notes={documents.filter((item) => item.category === 'Visit note' && item.status === 'ready').map((item) => item.name)}
          onClose={() => setComparing(false)}
          onAdd={() => {
            setComparing(false);
            setEditing('new');
          }}
          onOpen={(id) => go(`medications/${id}`)}
        />
      )}
    </Page>
  );
}

type Put = (next: Medication, words: string) => Promise<boolean>;

function Detail({ medicine, onLog, onEdit, put }: { medicine: Medication; onLog: () => void; onEdit: () => void; put: Put }) {
  const { measurements, showMeasurement, setMedications, medications, save, go } = useStore();
  const names = useNames();
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [pattern, setPattern] = useState(false);
  const [time, setTime] = useState('12:00');
  const related = measurements.filter((item) => item.date && item.date >= medicine.started).sort(newestFirst).slice(0, 4);
  return (
    <>
      <a className="back" href="#medications">
        Back to medications
      </a>
      <section className="panel lead">
        <h2>Next: {medicine.next}</h2>
        <p>
          {medicine.amount} {medicine.unit}, {medicine.frequency.toLowerCase()}. {medicine.instructions && `${medicine.instructions}. `}
          Since {longDate(medicine.started)}.
        </p>
        <div className="actions">
          <button type="button" className="button is-primary" onClick={onLog}>
            Log dose
          </button>
          <button type="button" className="button" onClick={onEdit}>
            Edit
          </button>
          <button type="button" className="button" onClick={() => setRemoving(true)}>
            Delete
          </button>
        </div>
      </section>
      <section aria-labelledby="times">
        <h2 id="times">Times</h2>
        <ul className="rows">
          {medicine.times.map((at) => (
            <li key={at}>
              <span className="row-name">{at}</span>
              <button
                type="button"
                className="button"
                aria-label={`Remove ${at}`}
                onClick={() => void put({ ...medicine, times: medicine.times.filter((item) => item !== at) }, `${at} removed.`)}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
        {medicine.times.length === 0 && <p className="muted">No times set. Add one to get reminders.</p>}
        <div className="actions">
          <button type="button" className="button" onClick={() => setAdding(true)}>
            Add a time
          </button>
        </div>
        <SwitchRow label="Remind me" on={medicine.reminders} onChange={(on) => void put({ ...medicine, reminders: on }, `Reminders ${on ? 'on' : 'off'}.`)} />
      </section>
      <section aria-labelledby="history">
        <h2 id="history">Dose history</h2>
        {medicine.doses.length === 0 ? (
          <p className="muted">No doses logged yet. Log your first dose to start tracking.</p>
        ) : (
          <ul className="rows">
            {medicine.doses.map((dose) => (
              <li key={dose.id}>
                <span className="row-name">{dose.kind === 'taken' ? 'Taken' : 'Skipped'}</span>
                <span className="row-meta">{dose.when}</span>
                {dose.reason && <span className="row-meta">Reason: {dose.reason.toLowerCase()}</span>}
              </li>
            ))}
          </ul>
        )}
        {medicine.doses.length > 0 && (
          <div className="actions">
            <button type="button" className="button" aria-expanded={pattern} onClick={() => setPattern(!pattern)}>
              Find my usual time
            </button>
          </div>
        )}
        {pattern && <p role="status">You usually log this within 10 minutes of the time you set. Your times stay as they are.</p>}
      </section>
      <section aria-labelledby="labs">
        <h2 id="labs">Lab results while taking this</h2>
        <p className="muted">These share dates only. That does not mean one caused the other.</p>
        <ul className="rows">
          {related.map((item) => (
            <li key={item.id}>
              <span className="row-name">
                {names(item.biomarkerId)}, {item.value} {item.unit}
              </span>
              <button type="button" className="button" aria-label={`See ${names(item.biomarkerId)}`} onClick={() => showMeasurement(item)}>
                See
              </button>
              <span className="row-meta">{longDate(item.date)}</span>
            </li>
          ))}
        </ul>
        {related.length === 0 && <p className="muted">No lab results collected during this time.</p>}
      </section>
      {adding && (
        <SaveDialog
          title="Add a time"
          action="Add time"
          failure="No time was added."
          ready={time !== '' && !medicine.times.includes(time)}
          onClose={() => setAdding(false)}
          onSave={() => put({ ...medicine, times: [...medicine.times, time].sort() }, `${time} added.`)}
        >
          <Field label="Time of day">
            <input className="input" type="time" value={time} onChange={(event) => setTime(event.target.value)} />
          </Field>
        </SaveDialog>
      )}
      {removing && (
        <SaveDialog
          title={`Delete ${medicine.name}?`}
          action="Delete"
          failure={`${medicine.name} is still on your list.`}
          onClose={() => setRemoving(false)}
          onSave={async () => {
            const before = medications;
            const gone = await save(() => setMedications(before.filter((item) => item.id !== medicine.id)), `${medicine.name} deleted.`, () => setMedications(before));
            if (gone) go('medications');
            return gone;
          }}
        >
          <p>This removes it from your list with its times and dose history. It does not mean you should stop taking it. Ask your doctor or pharmacist first.</p>
        </SaveDialog>
      )}
    </>
  );
}

function LogDose({ medicine, put, onClose }: { medicine: Medication; put: Put; onClose: () => void }) {
  const [kind, setKind] = useState<'taken' | 'skipped'>('taken');
  const [reason, setReason] = useState('Forgot');
  return (
    <SaveDialog
      title={`Log ${medicine.name}`}
      action={kind === 'taken' ? 'Save as taken' : 'Save as skipped'}
      failure="No dose was recorded."
      onClose={onClose}
      onSave={() =>
        put(
          { ...medicine, doses: [{ id: `s${Date.now()}`, when: 'Today, 12:04', kind, reason: kind === 'skipped' ? reason : undefined }, ...medicine.doses] },
          `${medicine.name} logged as ${kind}, 12:04.`,
        )
      }
    >
      <p>
        {medicine.amount} {medicine.unit}. Time: now, 12:04.
      </p>
      <Choice wide label="What happened" options={[['taken', 'Taken'], ['skipped', 'Skipped']]} value={kind} onChange={setKind} />
      {kind === 'skipped' && <Choice chips label="Reason" options={SKIP_REASONS.map((item) => [item, item] as const)} value={reason} onChange={setReason} />}
    </SaveDialog>
  );
}

function MedicineForm({ medicine, onSave, onClose }: { medicine: Medication | null; onSave: (next: Medication) => Promise<boolean>; onClose: () => void }) {
  const [form, setForm] = useState({
    name: medicine?.name ?? '',
    generic: medicine?.generic ?? '',
    amount: medicine?.amount ?? '',
    unit: medicine?.unit ?? 'mg tablet',
    frequency: medicine?.frequency ?? 'Once daily',
    instructions: medicine?.instructions ?? '',
  });
  const set = (key: keyof typeof form) => (event: { target: { value: string } }) => setForm({ ...form, [key]: event.target.value });
  return (
    <SaveDialog
      title={medicine ? `Edit ${medicine.name}` : 'Add a medicine'}
      action={medicine ? 'Save changes' : 'Add medicine'}
      failure={medicine ? 'The old details are unchanged.' : 'Nothing was added.'}
      ready={form.name.trim() !== ''}
      onClose={onClose}
      onSave={() =>
        onSave({ ...(medicine ?? { id: `m${Date.now()}`, times: ['08:00'], next: 'Tomorrow, 08:00', started: '2026-04-20', reminders: true, doses: [] }), ...form, name: form.name.trim() })
      }
    >
      <p>Copy this from the label. The app never suggests a dose.</p>
      <Field label="Name">
        <input className="input" value={form.name} onChange={set('name')} />
      </Field>
      <Field label="Generic name, if the label has one">
        <input className="input" value={form.generic} onChange={set('generic')} />
      </Field>
      <div className="pair">
        <Field label="Amount">
          <input className="input" inputMode="decimal" value={form.amount} onChange={set('amount')} />
        </Field>
        <Field label="Unit">
          <input className="input" value={form.unit} onChange={set('unit')} />
        </Field>
      </div>
      <Field label="How often">
        <select className="input" value={form.frequency} onChange={set('frequency')}>
          {FREQUENCIES.map((item) => (
            <option key={item}>{item}</option>
          ))}
        </select>
      </Field>
      <Field label="Instructions">
        <input className="input" value={form.instructions} onChange={set('instructions')} />
      </Field>
    </SaveDialog>
  );
}

function Reminders({ put }: { put: Put }) {
  const { medications, save, setToast } = useStore();
  const [rules, setRules] = useState({ start: '22:00', end: '07:00', most: '3', nudge: '15', weekends: true, cheers: true });
  const [failed, setFailed] = useState(false);
  const set = (key: 'start' | 'end' | 'most' | 'nudge') => (event: { target: { value: string } }) => setRules({ ...rules, [key]: event.target.value });
  return (
    <>
      <section aria-labelledby="who">
        <h2 id="who">Remind me about</h2>
        {medications.map((item) => (
          <SwitchRow
            key={item.id}
            label={item.name}
            hint={item.times.length ? `At ${item.times.join(' and ')}` : 'No times set'}
            on={item.reminders}
            onChange={(on) => void put({ ...item, reminders: on }, `${item.name} reminders ${on ? 'on' : 'off'}.`)}
          />
        ))}
      </section>
      <section aria-labelledby="rules" className="stack">
        <h2 id="rules">When and how often</h2>
        <div className="pair">
          <Field label="Quiet from">
            <input className="input" type="time" value={rules.start} onChange={set('start')} />
          </Field>
          <Field label="Quiet until">
            <input className="input" type="time" value={rules.end} onChange={set('end')} />
          </Field>
          <Field label="Most reminders per dose">
            <input className="input" type="number" min="1" max="10" value={rules.most} onChange={set('most')} />
          </Field>
          <Field label="Minutes between reminders">
            <input className="input" type="number" min="1" max="120" value={rules.nudge} onChange={set('nudge')} />
          </Field>
        </div>
        <SwitchRow label="Remind me at weekends" on={rules.weekends} onChange={(on) => setRules({ ...rules, weekends: on })} />
        <SwitchRow label="Celebration messages" on={rules.cheers} onChange={(on) => setRules({ ...rules, cheers: on })} />
        {failed && (
          <p className="save-error" role="alert">
            Not saved. Your old reminder settings still apply. Try again.
          </p>
        )}
        <div className="actions">
          <button type="button" className="button is-primary" onClick={async () => setFailed(!(await save(() => {}, 'Reminder settings updated.')))}>
            Save reminder settings
          </button>
          <button type="button" className="button" onClick={() => setToast({ text: 'Test reminder: notifications are configured and ready.' })}>
            Send a test
          </button>
        </div>
      </section>
      <section aria-labelledby="sent">
        <h2 id="sent">Reminders sent</h2>
        <ul className="rows">
          <li>
            <span className="row-name">Metformin</span>
            <span className="row-meta">Today, 08:00</span>
            <span className="row-meta">You logged the dose</span>
          </li>
          <li>
            <span className="row-name">Metoprolol</span>
            <span className="row-meta">Today, 08:00</span>
            <span className="row-meta">You logged the dose</span>
          </li>
        </ul>
        <details className="more-info">
          <summary>Technical status</summary>
          <p>Scheduler: running. Sent this hour: 0. Last 7 days: 28. Last 30 days: 112. Answered in the last 7 days: 26 of 28.</p>
        </details>
      </section>
    </>
  );
}

function Progress() {
  const { medications } = useStore();
  return (
    <>
      <section aria-labelledby="month">
        <h2 id="month">Doses taken, last 4 weeks</h2>
        <ul className="rows">
          {medications.map((item) => {
            const [taken, expected] = TAKEN[item.id] ?? [0, 0];
            return (
              <li key={item.id}>
                <span className="row-name">{item.name}</span>
                <span className="row-value">{expected ? `${taken} of ${expected}` : 'Nothing yet'}</span>
                <progress max={expected || 1} value={taken} aria-label={`${item.name}, doses taken`} />
              </li>
            );
          })}
        </ul>
      </section>
      <section aria-labelledby="streak">
        <h2 id="streak">Streaks and milestones</h2>
        <ul className="rows">
          <li>
            <span className="row-name">Current streak</span>
            <span className="row-value">{count(6, 'day')}</span>
          </li>
          <li>
            <span className="row-name">First week logged</span>
            <span className="row-meta">Feb 8</span>
          </li>
          <li>
            <span className="row-name">30 days logged</span>
            <span className="row-meta">Not yet</span>
          </li>
        </ul>
        <p className="muted">You can hide streaks in Settings, under Preferences.</p>
      </section>
    </>
  );
}

function Compare({ notes, onClose, onAdd, onOpen }: { notes: string[]; onClose: () => void; onAdd: () => void; onOpen: (id: string) => void }) {
  const [note, setNote] = useState('');
  return (
    <Dialog title="Compare with a document" onClose={onClose}>
      <p>Pick a visit note to see where its medicines differ from your list. Nothing changes until you say so.</p>
      <Field label="Document">
        <select className="input" value={note} onChange={(event) => setNote(event.target.value)}>
          <option value="">Choose a document</option>
          {notes.map((item) => (
            <option key={item}>{item}</option>
          ))}
        </select>
      </Field>
      {note && (
        <ul className="rows">
          <li>
            <span className="row-name">Metformin 500 mg</span>
            <span className="row-meta">Already on your list</span>
          </li>
          <li>
            <span className="row-name">Metoprolol 25 mg</span>
            <button type="button" className="button" onClick={() => onOpen('m2')}>
              Review
            </button>
            <span className="row-meta">Differs from your list, which says 50 mg. Ask your doctor or pharmacist which is right.</span>
          </li>
          <li>
            <span className="row-name">Folic acid 1 mg</span>
            <button type="button" className="button" onClick={onAdd}>
              Add
            </button>
            <span className="row-meta">Not on your list</span>
          </li>
        </ul>
      )}
    </Dialog>
  );
}
