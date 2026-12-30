import { useState } from 'react';
import { Field } from '../components/controls';
import { useStore } from '../store';

/** Everything before the records open. Password boxes are switched off: a preview page must never collect one. */
export function Welcome({ mode }: { mode: 'lock' | 'setup' | 'recover' }) {
  const { go, setScene, scene } = useStore();
  const [name, setName] = useState('');
  const password = (label: string, hint: string) => (
    <Field label={label} hint={hint}>
      <input className="input" disabled placeholder="Switched off in the preview" />
    </Field>
  );
  return (
    <main className="welcome">
      <p className="wordmark">
        ASCLEXIS<sup>+</sup>
      </p>
      {mode === 'lock' && (
        <section className="panel lead">
          <h1>Locked</h1>
          <p>My Health Profile. Your records are encrypted on this device.</p>
          {password('Password', 'The app checks it here.')}
          <button type="button" className="button is-primary" onClick={() => go('overview')}>
            Unlock
          </button>
          <p>
            <a href="#recover">I forgot my password</a>
          </p>
          <p>
            <a href="#setup">Create a new profile</a>
          </p>
        </section>
      )}
      {mode === 'setup' && (
        <section className="panel lead">
          <h1>Understand your lab results, privately</h1>
          <p>Your records stay on this device, encrypted, and work without internet.</p>
          <Field label="Profile name">
            <input className="input" placeholder="My Health Profile" value={name} onChange={(event) => setName(event.target.value)} />
          </Field>
          {password('Password', 'At least 8 characters, with an uppercase letter, a lowercase letter and a digit.')}
          <button
            type="button"
            className="button is-primary"
            onClick={() => {
              if (scene !== 'empty') setScene('empty');
              go('overview');
            }}
          >
            Create profile
          </button>
          <p>
            Already have one? <a href="#lock">Unlock it</a>
          </p>
        </section>
      )}
      {mode === 'recover' && (
        <section className="panel lead">
          <h1>Recover your profile</h1>
          <p>Use your saved recovery code to choose a new password.</p>
          {password('Recovery code', 'Spacing and capital letters do not matter.')}
          {password('New password', 'At least 8 characters, with an uppercase letter, a lowercase letter and a digit.')}
          <button type="button" className="button is-primary" onClick={() => go('overview')}>
            Reset password
          </button>
          <p>
            <a href="#lock">Back</a>
          </p>
        </section>
      )}
      <p className="muted">
        Educational only, not medical advice. <a href="#about">About Asclexis</a>
      </p>
    </main>
  );
}
