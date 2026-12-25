import { useState } from 'react';
import { Dialog } from '../components/Dialog';
import { Page } from '../components/Page';
import type { Medication } from '../types';

interface Props {
  medications: Medication[];
  logged: Record<string, string>;
  /** Resolves false when the save failed. */
  onLog: (id: string, kind: 'taken' | 'skipped') => Promise<boolean>;
}

export function Medications({ medications, logged, onLog }: Props) {
  const [dose, setDose] = useState<Medication | null>(null);
  return (
    <Page title="Medications">
      <ul className="rows meds">
        {medications.map((item) => (
          <li key={item.id}>
            <h2 className="med-name">{item.name}</h2>
            <button type="button" className="button" aria-label={`Log a dose of ${item.name}`} onClick={() => setDose(item)}>
              Log dose
            </button>
            <p className="row-meta">
              {item.dose}, {item.schedule.toLowerCase()}
              <br />
              <span className="med-next">Next: {item.next}</span>
              {logged[item.id] && (
                <>
                  <br />
                  {logged[item.id]}
                </>
              )}
            </p>
          </li>
        ))}
      </ul>
      {dose && <LogDose medication={dose} onLog={onLog} onClose={() => setDose(null)} />}
    </Page>
  );
}

function LogDose({ medication, onLog, onClose }: { medication: Medication; onLog: Props['onLog']; onClose: () => void }) {
  const [kind, setKind] = useState<'taken' | 'skipped'>('taken');
  const [state, setState] = useState<'idle' | 'saving' | 'failed'>('idle');
  const save = async () => {
    if (state === 'saving') return;
    setState('saving');
    if (await onLog(medication.id, kind)) onClose();
    else setState('failed');
  };
  return (
    <Dialog title={`Log ${medication.name}`} onClose={onClose}>
      <p>{medication.dose}. Time: now, 12:04.</p>
      <fieldset className="segmented is-wide">
        <legend className="sr-only">What happened</legend>
        {(['taken', 'skipped'] as const).map((option) => (
          <label key={option}>
            <input type="radio" name="dose" checked={kind === option} onChange={() => setKind(option)} />
            <span>{option === 'taken' ? 'Taken' : 'Skipped'}</span>
          </label>
        ))}
      </fieldset>
      {state === 'failed' && (
        <p className="save-error" role="alert">
          Not saved. No dose was recorded. Try again.
        </p>
      )}
      <div className="dialog-actions">
        <form method="dialog">
          <button className="button">Cancel</button>
        </form>
        <button type="button" className="button is-primary" onClick={save}>
          {state === 'saving' ? 'Saving' : kind === 'taken' ? 'Save as taken' : 'Save as skipped'}
        </button>
      </div>
    </Dialog>
  );
}
