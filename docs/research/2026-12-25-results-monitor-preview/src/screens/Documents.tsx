import { useState } from 'react';
import { Blank, SaveDialog } from '../components/controls';
import { Dialog } from '../components/Dialog';
import { Page } from '../components/Page';
import { count, longDate } from '../lab';
import { useStore } from '../store';
import type { Doc } from '../types';

const STATUS: Record<Doc['status'], string> = {
  ready: 'Read',
  reading: 'Reading now',
  scan: 'This is a photo. Its text has not been read yet.',
  failed: 'The app could not read this file.',
};

function useRetry() {
  const { setDocuments, setToast, save } = useStore();
  return async (doc: Doc) => {
    const set = (status: Doc['status']) => setDocuments((old) => old.map((item) => (item.id === doc.id ? { ...item, status } : item)));
    set('reading');
    const read = await save(() => set('ready'), `${doc.name} is read.`);
    if (!read) {
      set(doc.status);
      setToast({ text: `Not read. ${doc.name} is still in your library. Try again.` });
    }
  };
}

/** Shown here and in Review values, because a stuck document has no values to check yet. */
export function NeedsAttention() {
  const { documents } = useStore();
  const retry = useRetry();
  const stuck = documents.filter((item) => item.status !== 'ready');
  if (stuck.length === 0) return null;
  return (
    <section aria-labelledby="attention">
      <h2 id="attention">{count(stuck.length, 'document needs', 'documents need')} attention</h2>
      <ul className="rows">
        {stuck.map((doc) => (
          <li key={doc.id}>
            <span className="row-name">{doc.name}</span>
            <button type="button" className="button" aria-disabled={doc.status === 'reading' || undefined} onClick={() => doc.status !== 'reading' && void retry(doc)}>
              {doc.status === 'scan' ? 'Read the photo' : doc.status === 'reading' ? 'Reading' : 'Try again'}
            </button>
            <span className="row-meta">{STATUS[doc.status]}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Documents() {
  const { documents, setDocuments, measurements, save, setSheet, scene, setScene } = useStore();
  const [viewing, setViewing] = useState<Doc | null>(null);
  const [removing, setRemoving] = useState<Doc | null>(null);
  const [duplicate, setDuplicate] = useState(false);

  const add = (name: string) =>
    save(() => setDocuments((old) => [{ id: `d${Date.now()}`, name, category: 'Lab report', date: '2026-04-20', status: 'ready' }, ...old]), `${name} imported.`);
  const importSample = () => {
    if (scene === 'empty') setScene('ready');
    else if (documents.some((item) => item.name === 'Sample report')) setDuplicate(true);
    else void add('Sample report');
  };
  const ready = documents.filter((item) => item.status === 'ready');
  const valuesIn = (doc: Doc) => measurements.filter((item) => item.document === doc.name);

  return (
    <Page title="Documents" lead="Your reports, notes and scans. They stay on this device.">
      <section className="panel lead">
        <h2>Import a report</h2>
        <p>A PDF or a clear photo. The app reads the numbers, then you check them.</p>
        <button type="button" className="button is-primary" onClick={importSample}>
          Import a sample report
        </button>
        <p>In the app this opens your files, and you can drop a file here.</p>
      </section>
      <NeedsAttention />
      {ready.length === 0 ? (
        <Blank title="Your library is empty">
          <p>No documents yet. Import your first lab report above.</p>
        </Blank>
      ) : (
        <section aria-labelledby="library">
          <h2 id="library">Your library</h2>
          <ul className="rows">
            {ready.map((doc) => {
              const found = valuesIn(doc);
              const unchecked = found.filter((item) => !item.checked).length;
              return (
                <li key={doc.id}>
                  <span className="row-name">{doc.name}</span>
                  <button type="button" className="button" onClick={() => setViewing(doc)} aria-label={`Open ${doc.name}`}>
                    Open
                  </button>
                  <span className="row-meta">
                    {doc.category}, {longDate(doc.date)}
                    <br />
                    {found.length === 0 ? 'No lab values' : unchecked ? `${count(unchecked, 'value')} to check` : 'All values checked'}
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      )}
      {viewing && (
        <Dialog title={viewing.name} onClose={() => setViewing(null)}>
          <p>
            {viewing.category}, {longDate(viewing.date)}. {count(valuesIn(viewing).length, 'lab value')} read from it.
          </p>
          <div className="stack">
            {valuesIn(viewing)[0] && (
              <button
                type="button"
                className="button is-primary"
                onClick={() => {
                  setSheet({ kind: 'source', id: valuesIn(viewing)[0]!.id });
                  setViewing(null);
                }}
              >
                View the page
              </button>
            )}
            {valuesIn(viewing).some((item) => !item.checked) && (
              <a className="button" href="#review">
                Review its values
              </a>
            )}
            <button
              type="button"
              className="button"
              onClick={() => {
                setSheet({ kind: 'pin', id: viewing.name });
                setViewing(null);
              }}
            >
              Add to a pinboard
            </button>
            <button
              type="button"
              className="button"
              onClick={() => {
                setRemoving(viewing);
                setViewing(null);
              }}
            >
              Remove from library
            </button>
          </div>
        </Dialog>
      )}
      {removing && (
        <SaveDialog
          title="Remove this document?"
          action="Remove"
          failure="It is still in your library."
          onClose={() => setRemoving(null)}
          onSave={() => {
            const before = documents;
            return save(() => setDocuments(before.filter((item) => item.id !== removing.id)), `${removing.name} removed.`, () => setDocuments(before));
          }}
        >
          <p>{removing.name} leaves your library. Your original file is not touched.</p>
        </SaveDialog>
      )}
      {duplicate && (
        <SaveDialog title="Possible duplicate upload" action="Import anyway" failure="Nothing was imported." onClose={() => setDuplicate(false)} onSave={() => add('Sample report, copy')}>
          <p>Sample report looks like a file you already have.</p>
        </SaveDialog>
      )}
    </Page>
  );
}
