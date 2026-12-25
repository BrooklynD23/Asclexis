import { useId, useState, type FormEvent, type ReactNode } from 'react';
import { Dialog } from './Dialog';

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <small>{hint}</small>}
    </label>
  );
}

interface ChoiceProps<T extends string> {
  label: string;
  options: readonly (readonly [T, string])[];
  value: T;
  onChange: (value: T) => void;
  /** Chips wrap onto more lines. A segmented control keeps a short choice in one box. */
  chips?: boolean;
  wide?: boolean;
}

/** Real radio inputs, so arrow keys work everywhere one of several things is chosen. */
export function Choice<T extends string>({ label, options, value, onChange, chips, wide }: ChoiceProps<T>) {
  const name = useId();
  return (
    <fieldset className={`${chips ? 'chips' : 'segmented'}${wide ? ' is-wide' : ''}`}>
      <legend className="sr-only">{label}</legend>
      {options.map(([id, text]) => (
        <label key={id}>
          <input type="radio" name={name} checked={value === id} onChange={() => onChange(id)} />
          <span>{text}</span>
        </label>
      ))}
    </fieldset>
  );
}

export function SwitchRow({ label, hint, on, onChange }: { label: string; hint?: string; on: boolean; onChange: (on: boolean) => void }) {
  const id = useId();
  return (
    <div className="switch-row">
      <span id={id}>{label}</span>
      <button type="button" role="switch" className="switch" aria-checked={on} aria-labelledby={id} onClick={() => onChange(!on)} />
      {hint && <p>{hint}</p>}
    </div>
  );
}

interface SaveProps {
  title: string;
  action: string;
  /** What stays true when the save fails. */
  failure: string;
  onSave: () => Promise<boolean>;
  onClose: () => void;
  ready?: boolean;
  children?: ReactNode;
}

/** A window that asks, saves, and stays open with the reason when the save fails. */
export function SaveDialog({ title, action, failure, onSave, onClose, ready = true, children }: SaveProps) {
  const [state, setState] = useState<'idle' | 'saving' | 'failed'>('idle');
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (state === 'saving' || !ready) return;
    setState('saving');
    if (await onSave()) onClose();
    else setState('failed');
  };
  return (
    <Dialog title={title} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        {children}
        {state === 'failed' && (
          <p className="save-error" role="alert">
            Not saved. {failure} Try again.
          </p>
        )}
        <div className="dialog-actions">
          <button type="button" className="button" onClick={onClose}>
            Cancel
          </button>
          <button className="button is-primary" aria-disabled={!ready || state === 'saving' || undefined}>
            {state === 'saving' ? 'Saving' : action}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export function Blank({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="panel lead">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

/** The preview page cannot save files. It says so instead of pretending. */
export const NO_FILES = 'In the app this saves a file. The preview cannot.';
