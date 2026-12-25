import { useState } from 'react';
import { Blank, Choice, Field, SaveDialog } from '../components/controls';
import { Page } from '../components/Page';
import { count, longDate } from '../lab';
import { useNames, useStore } from '../store';
import type { FollowUp } from '../types';

interface Entry {
  id: string;
  kind: 'Lab results' | 'Visit notes' | 'Imaging' | 'Medicine started';
  title: string;
  detail: string;
  date?: string;
  open: () => void;
}

/** Everything with a date, built from the same records the other screens show. */
function useEntries(): Entry[] {
  const { measurements, documents, medications, go, setSheet, showMeasurement } = useStore();
  const names = useNames();
  const labs = documents.filter((doc) => doc.category === 'Lab report');
  const undated = measurements.filter((item) => !item.date);
  return [
    ...labs.map((doc): Entry => {
      const found = measurements.filter((item) => item.document === doc.name);
      const unchecked = found.filter((item) => !item.checked).length;
      return {
        id: doc.id,
        kind: 'Lab results',
        title: doc.name,
        detail: `${count(found.length, 'value')}. ${unchecked ? `${unchecked} to check` : 'All checked'}`,
        date: doc.date,
        open: () => (found[0] ? setSheet({ kind: 'source', id: found[0].id }) : go('documents')),
      };
    }),
    ...documents.filter((doc) => doc.category !== 'Lab report').map((doc): Entry => ({
      id: doc.id,
      kind: doc.category === 'Imaging' ? 'Imaging' : 'Visit notes',
      title: doc.name,
      detail: doc.status === 'ready' ? 'Read' : 'Not read yet',
      date: doc.date,
      open: () => go('documents'),
    })),
    ...medications.map((item): Entry => ({
      id: item.id,
      kind: 'Medicine started',
      title: item.name,
      detail: `${item.amount} ${item.unit}, ${item.frequency.toLowerCase()}`,
      date: item.started,
      open: () => go(`medications/${item.id}`),
    })),
    ...undated.map((item): Entry => ({
      id: item.id,
      kind: 'Lab results',
      title: `${names(item.biomarkerId)}, ${item.value} ${item.unit}`,
      detail: item.document,
      open: () => showMeasurement(item),
    })),
  ].sort((a, b) => (b.date ?? '').localeCompare(a.date ?? ''));
}

const KINDS = [['', 'Everything'], ['Lab results', 'Lab results'], ['Visit notes', 'Visit notes'], ['Imaging', 'Imaging'], ['Medicine started', 'Medicines']] as const;

function EntryRows({ entries }: { entries: Entry[] }) {
  const { setSheet } = useStore();
  return (
    <ul className="rows">
      {entries.map((entry) => (
        <li key={entry.id}>
          <span className="row-name">{entry.title}</span>
          <span className="row-buttons">
            <button type="button" className="button" aria-label={`Pin ${entry.title}`} onClick={() => setSheet({ kind: 'pin', id: entry.title })}>
              Pin
            </button>
            <button type="button" className="button" aria-label={`Open ${entry.title}`} onClick={entry.open}>
              Open
            </button>
          </span>
          <span className="row-meta">
            {entry.kind}
            {entry.date && `, ${longDate(entry.date)}`}
            <br />
            {entry.detail}
          </span>
        </li>
      ))}
    </ul>
  );
}

export function Timeline() {
  const [kind, setKind] = useState<string>('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const all = useEntries();
  const entries = all.filter((item) => !kind || item.kind === kind);
  const dated = entries.filter((item) => item.date && (!from || item.date >= from) && (!to || item.date <= to));
  const undated = entries.filter((item) => !item.date);
  if (all.length === 0) {
    return (
      <Page title="Timeline">
        <Blank title="No events yet">
          <p>Import documents or add medicines to see your health history here.</p>
          <a className="button is-primary" href="#documents">
            Import a document
          </a>
        </Blank>
      </Page>
    );
  }
  return (
    <Page title="Timeline" lead="Everything in your health record, newest first.">
      <div className="stack">
        <Choice chips label="Show" options={KINDS} value={kind as (typeof KINDS)[number][0]} onChange={setKind} />
        <div className="pair">
          <Field label="From">
            <input className="input" type="date" value={from} onChange={(event) => setFrom(event.target.value)} />
          </Field>
          <Field label="To">
            <input className="input" type="date" value={to} onChange={(event) => setTo(event.target.value)} />
          </Field>
        </div>
      </div>
      {dated.length === 0 ? <p role="status">Nothing matches. Try a wider date range.</p> : <EntryRows entries={dated} />}
      {undated.length > 0 && (
        <section aria-labelledby="undated">
          <h2 id="undated">No date on report</h2>
          <p className="muted">Add a date with "Correct it" and they join the timeline and the chart.</p>
          <EntryRows entries={undated} />
        </section>
      )}
    </Page>
  );
}

export function FollowUps() {
  const { followUps, setFollowUps, documents, save } = useStore();
  const [note, setNote] = useState('April visit note');
  const move = (item: FollowUp, state: FollowUp['state'], words: string) => {
    const set = (next: FollowUp['state']) => setFollowUps((old) => old.map((other) => (other.id === item.id ? { ...other, state: next } : other)));
    void save(() => set(state), words, () => set(item.state));
  };
  const suggested = followUps.filter((item) => item.state === 'suggested' && item.document === note);
  const notes = documents.filter((item) => item.category === 'Visit note' && item.status === 'ready');
  const list = followUps.filter((item) => item.state === 'open' || item.state === 'done');
  return (
    <Page title="Follow-ups" lead="Things your visit notes ask for. Each one shows the note's exact words.">
      <section aria-labelledby="todo">
        <h2 id="todo">Your checklist</h2>
        {list.length === 0 && <p className="muted">No follow-ups yet. Accept one from a visit note below.</p>}
        <ul className="rows">
          {list.map((item) => (
            <li key={item.id}>
              <span className={item.state === 'done' ? 'row-name is-done' : 'row-name'}>{item.title}</span>
              {item.state === 'open' ? (
                <button type="button" className="button is-primary" aria-label={`Mark ${item.title} done`} onClick={() => move(item, 'done', `${item.title} done.`)}>
                  Done
                </button>
              ) : (
                <button type="button" className="button" aria-label={`Reopen ${item.title}`} onClick={() => move(item, 'open', `${item.title} reopened.`)}>
                  Reopen
                </button>
              )}
              <span className="row-meta">
                {item.due ? `By ${longDate(item.due)}` : 'No clear date in the note. Review the timing yourself.'}
                <br />
                The note says: "{item.quote}"
              </span>
            </li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="found" className="stack">
        <h2 id="found">Found in your notes</h2>
        <Field label="Visit note">
          <select className="input" value={note} onChange={(event) => setNote(event.target.value)}>
            <option value="">Choose a document</option>
            {notes.map((item) => (
              <option key={item.id}>{item.name}</option>
            ))}
          </select>
        </Field>
        {suggested.length === 0 && <p className="muted">{note && notes.length ? 'No new follow-ups in this document.' : 'Choose a note to see what it asks for.'}</p>}
        <ul className="rows">
          {suggested.map((item) => (
            <li key={item.id}>
              <span className="row-name">{item.title}</span>
              <span className="row-buttons">
                <button type="button" className="button" aria-label={`Ignore ${item.title}`} onClick={() => move(item, 'ignored', `${item.title} ignored.`)}>
                  Ignore
                </button>
                <button type="button" className="button is-primary" aria-label={`Add ${item.title}`} onClick={() => move(item, 'open', `${item.title} added.`)}>
                  Add
                </button>
              </span>
              <span className="row-meta">The note says: "{item.quote}"</span>
            </li>
          ))}
        </ul>
      </section>
    </Page>
  );
}

export function Pinboards({ arg }: { arg?: string }) {
  const { pinboards, setPinboards, save, go, setToast } = useStore();
  const [naming, setNaming] = useState<'new' | 'rename' | null>(null);
  const [name, setName] = useState('');
  const [removing, setRemoving] = useState(false);
  const [note, setNote] = useState('');
  const [agreed, setAgreed] = useState(false);
  const board = pinboards.find((item) => item.id === arg);

  const nameDialog = naming && (
    <SaveDialog
      title={naming === 'new' ? 'Name a pinboard' : 'Rename pinboard'}
      action="Save"
      failure={naming === 'new' ? 'No pinboard was made.' : 'It keeps its old name.'}
      ready={name.trim() !== ''}
      onClose={() => setNaming(null)}
      onSave={() =>
        save(
          () => setPinboards((old) => (naming === 'new' ? [...old, { id: `b${Date.now()}`, name: name.trim(), items: [] }] : old.map((item) => (item.id === board?.id ? { ...item, name: name.trim() } : item)))),
          `${name.trim()}.`,
        )
      }
    >
      <Field label="Pinboard name">
        <input className="input" value={name} onChange={(event) => setName(event.target.value)} />
      </Field>
    </SaveDialog>
  );
  if (!board) {
    return (
      <Page
        title="Pinboards"
        lead="Keep selected records together, for example for one appointment."
        action={
          <button
            type="button"
            className="button"
            onClick={() => {
              setName('');
              setNaming('new');
            }}
          >
            New pinboard
          </button>
        }
      >
        {pinboards.length === 0 ? (
          <Blank title="No pinboards yet">
            <p>Create one, then pin records from Results, Documents or the Timeline.</p>
          </Blank>
        ) : (
          <ul className="rows">
            {pinboards.map((item) => (
              <li key={item.id}>
                <span className="row-name">{item.name}</span>
                <a className="button" href={`#pinboards/${item.id}`} aria-label={`Open ${item.name}`}>
                  Open
                </a>
                <span className="row-meta">{count(item.items.length, 'item')}</span>
              </li>
            ))}
          </ul>
        )}
        {nameDialog}
      </Page>
    );
  }
  return (
    <Page title={board.name}>
      <a className="back" href="#pinboards">
        Back to pinboards
      </a>
      <ul className="rows">
        {board.items.map((label) => (
          <li key={label}>
            <span className="row-name">{label}</span>
            <button
              type="button"
              className="button"
              aria-label={`Remove ${label}`}
              onClick={() => {
                const before = pinboards;
                void save(
                  () => setPinboards(before.map((item) => (item.id === board.id ? { ...item, items: item.items.filter((other) => other !== label) } : item))),
                  'Item unpinned.',
                  () => setPinboards(before),
                );
              }}
            >
              Remove
            </button>
          </li>
        ))}
      </ul>
      {board.items.length === 0 && <p className="muted">No pinned items yet. Pin records from Results, Documents or the Timeline.</p>}
      <div className="actions">
        <button
          type="button"
          className="button"
          onClick={() => {
            setName(board.name);
            setNaming('rename');
          }}
        >
          Rename
        </button>
        <button type="button" className="button" onClick={() => setRemoving(true)}>
          Delete pinboard
        </button>
      </div>
      <section aria-labelledby="packet" className="stack">
        <h2 id="packet">Make a packet from this board</h2>
        <Field label="Note, if you want one">
          <textarea className="input" rows={2} value={note} onChange={(event) => setNote(event.target.value)} />
        </Field>
        <label className="tick">
          <input type="checkbox" checked={agreed} onChange={(event) => setAgreed(event.target.checked)} />
          I confirm I want to assemble these selected records into an export.
        </label>
        <div className="actions">
          <button
            type="button"
            className="button is-primary"
            aria-disabled={!agreed || board.items.length === 0 || undefined}
            onClick={() => agreed && board.items.length > 0 && setToast({ text: `Packet of ${count(board.items.length, 'item')} ready. In the app this saves a file.` })}
          >
            Create packet
          </button>
        </div>
      </section>
      {nameDialog}
      {removing && (
        <SaveDialog
          title="Delete this pinboard?"
          action="Delete"
          failure="The pinboard is still here."
          onClose={() => setRemoving(false)}
          onSave={async () => {
            const before = pinboards;
            const gone = await save(() => setPinboards(before.filter((item) => item.id !== board.id)), `${board.name} deleted.`, () => setPinboards(before));
            if (gone) go('pinboards');
            return gone;
          }}
        >
          <p>The records themselves stay in your library.</p>
        </SaveDialog>
      )}
    </Page>
  );
}

export function SearchRecords({ arg }: { arg?: string }) {
  const { documents, measurements, followUps, go, showMeasurement } = useStore();
  const names = useNames();
  const [query, setQuery] = useState(arg ? decodeURIComponent(arg) : '');
  const [kind, setKind] = useState<'' | 'Document' | 'Result' | 'Visit note'>('');
  const [from, setFrom] = useState('');
  const [unchecked, setUnchecked] = useState(false);
  const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
  const records = [
    ...documents.map((item) => ({ id: item.id, kind: 'Document' as const, title: item.name, text: item.category, date: item.date as string | undefined, checked: true, open: () => go('documents') })),
    ...measurements.map((item) => ({ id: item.id, kind: 'Result' as const, title: `${names(item.biomarkerId)}, ${item.value} ${item.unit}`, text: item.document, date: item.date, checked: item.checked, open: () => showMeasurement(item) })),
    ...followUps.map((item) => ({ id: item.id, kind: 'Visit note' as const, title: item.document, text: `"${item.quote}"`, date: '2026-04-14' as string | undefined, checked: true, open: () => go('followups') })),
  ];
  const found = terms.length
    ? records.filter((item) => (!kind || item.kind === kind) && (!from || (item.date ?? '') >= from) && (!unchecked || !item.checked) && terms.every((term) => `${item.title} ${item.text}`.toLowerCase().includes(term)))
    : [];
  return (
    <Page title="Search all records" lead="Finds words in your documents, notes and results.">
      <div className="stack">
        <input className="input" type="search" aria-label="Search all records" placeholder="For example fasting" value={query} onChange={(event) => setQuery(event.target.value)} />
        <Choice chips label="Kind" options={[['', 'Everything'], ['Document', 'Documents'], ['Result', 'Results'], ['Visit note', 'Visit notes']]} value={kind} onChange={setKind} />
        <Field label="From">
          <input className="input" type="date" value={from} onChange={(event) => setFrom(event.target.value)} />
        </Field>
        <label className="tick">
          <input type="checkbox" checked={unchecked} onChange={(event) => setUnchecked(event.target.checked)} />
          Only values I have not checked
        </label>
      </div>
      <p role="status">{terms.length === 0 ? 'Type a word to start.' : found.length === 0 ? 'No matching records. Try another word, or fewer filters.' : count(found.length, 'match', 'matches')}</p>
      <ul className="rows">
        {found.map((item) => (
          <li key={item.id}>
            <span className="row-name">{item.title}</span>
            <button type="button" className="button" aria-label={`Open ${item.title}`} onClick={item.open}>
              Open
            </button>
            <span className="row-meta">
              {item.kind}, {longDate(item.date)}
              <br />
              {item.text}
            </span>
          </li>
        ))}
      </ul>
    </Page>
  );
}
