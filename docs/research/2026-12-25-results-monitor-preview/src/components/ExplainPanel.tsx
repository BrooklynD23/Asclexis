import { useEffect, useState } from 'react';
import { longDate, PLACE_WORDS, rangePlace, rangeWords } from '../lab';
import { useStore } from '../store';
import type { Biomarker, Measurement } from '../types';

/** The approved refusal (ESCALATE_TEMPLATE). Do not reword. */
export const ESCALATE =
  "This is a question for your doctor or pharmacist. Asclexis can explain what your verified results say, but it can't advise on diagnosis, treatment, or medication decisions. Please bring this question to your clinician.";

/** Mounted per result, so an explanation never stays on screen under another number. */
export function ExplainPanel({ biomarker, reading }: { biomarker: Biomarker; reading: Measurement }) {
  const { scene, stricter, check, saves, setSheet } = useStore();
  const [state, setState] = useState<'idle' | 'loading' | 'done'>('idle');
  const [sources, setSources] = useState(false);
  useEffect(() => {
    if (state !== 'loading') return undefined;
    const timer = setTimeout(() => setState('done'), 700);
    return () => clearTimeout(timer);
  }, [state]);

  const source = () => setSheet({ kind: 'source', id: reading.id });
  const name = biomarker.name.toLowerCase();

  if (state !== 'done') {
    return (
      <section className="panel explain is-closed">
        <h2>Want this result explained in plain language?</h2>
        <button type="button" className="button" aria-disabled={state === 'loading' || undefined} onClick={() => setState('loading')}>
          {state === 'loading' ? 'Reading your report' : 'Explain this result'}
        </button>
      </section>
    );
  }
  if (!reading.checked) {
    return (
      <section className="panel explain" role="status">
        <h2>Check this number first</h2>
        <p>An explanation is only as good as the number behind it. Compare {reading.value} {reading.unit} with your report.</p>
        <div className="actions">
          <button type="button" className="button is-primary" onClick={source}>
            See it on the report
          </button>
          <button type="button" className="button" onClick={() => void check([reading.id], true)}>
            {saves[reading.id] === 'saving' ? 'Saving' : 'Mark checked'}
          </button>
        </div>
      </section>
    );
  }
  if (scene === 'withheld') {
    return (
      <section className="panel explain" role="status">
        <h2>Asclexis could not produce a safe explanation for this result.</h2>
        <p>{ESCALATE}</p>
      </section>
    );
  }
  return (
    <section className="panel explain" aria-label={`Explanation of your ${name} result`}>
      <h2>Your {name} result, explained</h2>
      <p className="muted">Sample text. In the app, AI on this device writes this, and every sentence points to its source.</p>
      <p>
        Your {name} was {reading.value} {reading.unit} on {longDate(reading.date)}{' '}
        <button type="button" className="cite" onClick={source} aria-label="Source 1: your report">
          1
        </button>
        . {rangePlace(reading) === 'none' ? 'Your report prints no range for it' : `${PLACE_WORDS[rangePlace(reading)]}, which is ${rangeWords(reading)}`}{' '}
        <button type="button" className="cite" onClick={source} aria-label="Source 1: your report">
          1
        </button>
        . {biomarker.about?.replace(/\.$/, '')}
        {biomarker.about && (
          <>
            {' '}
            <button type="button" className="cite" onClick={() => setSources(true)} aria-label="Source 2: app reference text">
              2
            </button>
            .
          </>
        )}
      </p>
      <h3>Questions you could ask your clinician</h3>
      <ul className="bullets">
        <li>What does this result mean for me?</li>
        <li>Should this test be repeated, and when?</li>
        <li>Could anything I take or did that day affect it?</li>
      </ul>
      {(sources || stricter) && (
        <ol className="sources">
          <li>
            {reading.document}, page {reading.page}
          </li>
          {biomarker.about && <li>The app's own reference text: "{biomarker.about}"</li>}
        </ol>
      )}
      <div className="actions">
        {!stricter && (
          <button type="button" className="button" aria-expanded={sources} onClick={() => setSources(!sources)}>
            {sources ? 'Hide sources' : 'Show sources'}
          </button>
        )}
        <button type="button" className="button" onClick={() => setState('loading')}>
          Explain again
        </button>
        <a className="button" href="#ask">
          Ask a question
        </a>
      </div>
    </section>
  );
}
