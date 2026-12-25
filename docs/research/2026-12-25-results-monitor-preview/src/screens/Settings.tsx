import { useState } from 'react';
import { Choice, Field, NO_FILES, SaveDialog, SwitchRow } from '../components/controls';
import { Page } from '../components/Page';
import { useStore } from '../store';

const SECTIONS = [['preferences', 'Preferences'], ['security', 'Profile and backups'], ['privacy', 'Assistant and privacy'], ['advanced', 'Advanced']] as const;
type Section = (typeof SECTIONS)[number][0];
type Ask = 'restore' | 'delete' | 'external' | 'donation' | 'recovery' | 'memory' | null;
const DONATIONS = ['Improve the assistant model', 'Create practice data', 'Find assistant mistakes'];

export function Settings({ arg }: { arg?: string }) {
  const { go } = useStore();
  const section = SECTIONS.find(([id]) => id === arg)?.[0] ?? 'preferences';
  return (
    <Page title="Settings">
      <Choice chips label="Settings sections" options={SECTIONS} value={section} onChange={(next: Section) => go(`settings/${next}`)} />
      {section === 'preferences' && <Preferences />}
      {section === 'security' && <Security />}
      {section === 'privacy' && <Privacy />}
      {section === 'advanced' && <Advanced />}
    </Page>
  );
}

function Preferences() {
  const { theme, setTheme, light, setLight } = useStore();
  const [on, setOn] = useState({ voice: false, streaks: true });
  return (
    <section className="stack">
      <h2>How it looks</h2>
      <Choice label="Version" options={[['dark', 'Dark'], ['light', 'Light']]} value={theme} onChange={setTheme} />
      <Choice label="Lighting" options={[['calm', 'Calm'], ['glow', 'Glow']]} value={light} onChange={setLight} />
      <h2>Medicines</h2>
      <Field label="Time zone" hint="Used for streaks and reminders.">
        <select className="input">
          <option>Same as this device</option>
          <option>New York</option>
          <option>Los Angeles</option>
        </select>
      </Field>
      <SwitchRow label="Log doses by voice" hint="Speech is handled by your browser." on={on.voice} onChange={(voice) => setOn({ ...on, voice })} />
      <SwitchRow label="Show streaks" hint="Milestones stay visible either way." on={on.streaks} onChange={(streaks) => setOn({ ...on, streaks })} />
    </section>
  );
}

/** Password boxes stay switched off here: a preview page must never collect one. */
const PasswordNote = () => <p className="muted">The app asks for your password here. The preview does not.</p>;

function Security() {
  const { save, setToast, go } = useStore();
  const [backups, setBackups] = useState(['Apr 12, 2026, 21:00', 'Apr 5, 2026, 21:00']);
  const [often, setOften] = useState<'Off' | 'Daily' | 'Weekly'>('Weekly');
  const [ask, setAsk] = useState<Ask>(null);
  const [copy, setCopy] = useState(false);
  return (
    <>
      <section className="stack">
        <h2>Backups</h2>
        <p className="muted">A complete copy of this profile that you can restore. It is made on this device.</p>
        <Choice label="Automatic backups" options={[['Off', 'Off'], ['Daily', 'Daily'], ['Weekly', 'Weekly']]} value={often} onChange={setOften} />
        <div className="actions">
          <button type="button" className="button is-primary" onClick={() => void save(() => setBackups((old) => ['Today, 12:04', ...old]), 'Backup made.')}>
            Back up now
          </button>
        </div>
        <ul className="rows">
          {backups.map((at, index) => (
            <li key={`${at}${index}`}>
              <span className="row-name">{at}</span>
              <span className="row-buttons">
                <button type="button" className="button" aria-label={`Save the backup from ${at}`} onClick={() => setToast({ text: NO_FILES })}>
                  Save
                </button>
                <button type="button" className="button" aria-label={`Restore the backup from ${at}`} onClick={() => setAsk('restore')}>
                  Restore
                </button>
              </span>
            </li>
          ))}
        </ul>
      </section>
      <section className="stack">
        <h2>Recovery code</h2>
        <p className="muted">It unlocks this profile if you forget your password. Without one, a forgotten password means your records cannot be opened.</p>
        <div className="actions">
          <button type="button" className="button" onClick={() => setAsk('recovery')}>
            Replace recovery code
          </button>
        </div>
      </section>
      <section className="stack">
        <h2>Delete this profile</h2>
        <p className="muted">Permanently deletes this profile and the backups stored on this device.</p>
        <div className="actions">
          <button type="button" className="button" onClick={() => setAsk('delete')}>
            Delete profile
          </button>
        </div>
      </section>
      {ask === 'restore' && (
        <SaveDialog title="Restore this backup?" action="Restore" failure="Your current data is unchanged." onClose={() => setAsk(null)} onSave={() => save(() => {}, 'Backup restored.')}>
          <p>This replaces your current data with the copy.</p>
          <PasswordNote />
        </SaveDialog>
      )}
      {ask === 'recovery' && (
        <SaveDialog title="Replace your recovery code?" action="Make a new code" failure="Your old code still works." onClose={() => setAsk(null)} onSave={() => save(() => {}, 'New code made. The app shows it once.')}>
          <p>The old code stops working. Write the new one down and keep it somewhere safe.</p>
          <PasswordNote />
        </SaveDialog>
      )}
      {ask === 'delete' && (
        <SaveDialog
          title="Delete this profile?"
          action="Permanently delete"
          failure="Nothing was removed."
          ready={copy}
          onClose={() => setAsk(null)}
          onSave={async () => {
            const gone = await save(() => {});
            if (gone) go('setup');
            return gone;
          }}
        >
          <p>1. Take a backup first and save it somewhere else.</p>
          <label className="tick">
            <input type="checkbox" checked={copy} onChange={(event) => setCopy(event.target.checked)} />
            I confirm I have a copy, or I don't want one
          </label>
          <p>2. Confirm your password.</p>
          <PasswordNote />
        </SaveDialog>
      )}
    </>
  );
}

function Privacy() {
  const { save } = useStore();
  const [step, setStep] = useState(true);
  const [external, setExternal] = useState(false);
  const [donate, setDonate] = useState<string[]>([]);
  const [memory, setMemory] = useState(['Prefers short answers']);
  const [entry, setEntry] = useState('');
  const [ask, setAsk] = useState<Ask>(null);
  const [stopping, setStopping] = useState('');
  return (
    <>
      <section className="stack">
        <h2>Assistant</h2>
        <SwitchRow label="Step-by-step assistant" hint="When off, answers come from the simpler search path." on={step} onChange={setStep} />
        <h2>What the assistant remembers</h2>
        <ul className="rows">
          {memory.map((item) => (
            <li key={item}>
              <span className="row-name">{item}</span>
              <button type="button" className="button" aria-label={`Forget ${item}`} onClick={() => void save(() => setMemory(memory.filter((other) => other !== item)), 'Forgotten.', () => setMemory(memory))}>
                Forget
              </button>
            </li>
          ))}
        </ul>
        {memory.length === 0 && <p className="muted">Nothing yet. Add something the assistant should remember.</p>}
        <div className="actions">
          <button type="button" className="button" onClick={() => setAsk('memory')}>
            Add something
          </button>
        </div>
      </section>
      <section className="stack">
        <h2>Outside AI services</h2>
        <SwitchRow
          label="Use an outside AI service"
          hint="Off: everything stays on this device. On: your questions are sent to the provider you choose, after strict automatic redaction."
          on={external}
          onChange={(on) => (on ? setAsk('external') : setExternal(false))}
        />
        {external && (
          <Field label="Provider" hint="The app also asks for a key and a model. The preview does not.">
            <select className="input">
              <option>OpenAI</option>
              <option>Anthropic</option>
            </select>
          </Field>
        )}
      </section>
      <section className="stack">
        <h2>Data donation</h2>
        <p className="muted">Off unless you turn it on. Donated copies stay on this device and go through strict automatic redaction, which can miss some names and dates in free text.</p>
        {DONATIONS.map((item) => (
          <SwitchRow
            key={item}
            label={item}
            on={donate.includes(item)}
            onChange={(on) => {
              if (on) void save(() => setDonate([...donate, item]), 'Donation on.');
              else {
                setStopping(item);
                setAsk('donation');
              }
            }}
          />
        ))}
      </section>
      {ask === 'external' && (
        <SaveDialog title="Send questions to an outside service?" action="I understand, turn on" failure="Everything still stays on this device." onClose={() => setAsk(null)} onSave={() => save(() => setExternal(true), 'Outside AI is on.')}>
          <p>Your health data will be sent to the provider and handled under its privacy policy. You can turn this off at any time.</p>
        </SaveDialog>
      )}
      {ask === 'donation' && (
        <SaveDialog title="Stop and delete the copies?" action="Yes, stop and delete" failure="Nothing was deleted." onClose={() => setAsk(null)} onSave={() => save(() => setDonate(donate.filter((item) => item !== stopping)), 'Donation stopped.')}>
          <p>The donated copies for "{stopping}" are deleted. Your own records are not touched. A model already tuned with them is not changed.</p>
        </SaveDialog>
      )}
      {ask === 'memory' && (
        <SaveDialog title="Remember something" action="Add" failure="Nothing was added." ready={entry.trim() !== ''} onClose={() => setAsk(null)} onSave={() => save(() => setMemory([...memory, entry.trim()]), 'Remembered.')}>
          <Field label="What should it remember?">
            <input className="input" value={entry} onChange={(event) => setEntry(event.target.value)} />
          </Field>
        </SaveDialog>
      )}
    </>
  );
}

function Advanced() {
  const { save, setToast } = useStore();
  const [tier, setTier] = useState<'low' | 'mid' | 'high'>('mid');
  const [ocr, setOcr] = useState(true);
  const [checked, setChecked] = useState(false);
  return (
    <>
      <section className="stack">
        <h2>AI model on this device</h2>
        <Choice chips label="Model" options={[['low', 'Small, fastest'], ['mid', 'Medium, recommended'], ['high', 'Large, slowest']]} value={tier} onChange={(next) => void save(() => setTier(next), 'Model changed.')} />
        <p className="muted">{{ low: 'Qwen2.5 0.5B', mid: 'Phi-4-mini', high: 'BioMistral 7B' }[tier]}</p>
        <div className="actions">
          <button type="button" className="button" onClick={() => setChecked(true)}>
            Check this computer
          </button>
        </div>
        {checked && <p role="status">Sample result: 16 GB memory, 8 cores, 120 GB free, no graphics card. Medium fits.</p>}
      </section>
      <section className="stack">
        <h2>Document import</h2>
        <SwitchRow label="Read text in scans and photos" hint="Uses the reader built into the app." on={ocr} onChange={setOcr} />
      </section>
      <section className="stack">
        <h2>Health of the installation</h2>
        <ul className="rows">
          {['Text reader', 'Encryption', 'AI model'].map((item) => (
            <li key={item}>
              <span className="row-name">{item}</span>
              <span className="row-meta">Working</span>
            </li>
          ))}
        </ul>
        <div className="actions">
          <button type="button" className="button" onClick={() => setToast({ text: 'Checked again. Everything is working.' })}>
            Check again
          </button>
        </div>
      </section>
      <section className="stack">
        <h2>Your feedback on answers</h2>
        <p className="muted">14 ratings: 11 helpful, 3 not helpful. Stored on this device only.</p>
        <div className="actions">
          <button type="button" className="button" onClick={() => setToast({ text: NO_FILES })}>
            Save feedback as a file
          </button>
        </div>
      </section>
    </>
  );
}
