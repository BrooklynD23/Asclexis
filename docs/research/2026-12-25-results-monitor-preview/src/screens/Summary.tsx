import { useState } from 'react';
import { Blank, Choice, Field, NO_FILES } from '../components/controls';
import { Page } from '../components/Page';
import { count, longDate, newestFirst, PLACE_WORDS, rangePlace, rangeWords } from '../lab';
import { useStore } from '../store';

const KINDS = [['doctor', 'Doctor summary'], ['visit', 'Visit packet'], ['data', 'My data']] as const;

function Ticks({ options, value, onChange }: { options: string[]; value: string[]; onChange: (next: string[]) => void }) {
  return (
    <fieldset className="stack">
      <legend>Include</legend>
      {options.map((item) => (
        <label className="tick" key={item}>
          <input type="checkbox" checked={value.includes(item)} onChange={() => onChange(value.includes(item) ? value.filter((other) => other !== item) : [...value, item])} />
          {item}
        </label>
      ))}
    </fieldset>
  );
}

export function Summary() {
  const { measurements } = useStore();
  const [kind, setKind] = useState<(typeof KINDS)[number][0]>('doctor');
  return (
    <Page title="Doctor summary" lead="Take your results to an appointment, or take your data with you.">
      {measurements.length === 0 ? (
        <Blank title="Nothing to share yet">
          <p>Import a report and check its values first.</p>
          <a className="button is-primary" href="#documents">
            Go to Documents
          </a>
        </Blank>
      ) : (
        <>
          <Choice label="What to make" options={KINDS} value={kind} onChange={setKind} />
          {kind === 'doctor' && <Doctor />}
          {kind === 'visit' && <Visit />}
          {kind === 'data' && <MyData />}
        </>
      )}
    </Page>
  );
}

function Doctor() {
  const { measurements, biomarkers, setToast } = useStore();
  const sections = ['Results summary', 'Changes over time', "Values outside the report's range", 'Questions for your clinician'];
  const [include, setInclude] = useState(sections);
  const [made, setMade] = useState(false);
  const unchecked = measurements.filter((item) => !item.checked).length;
  const rows = biomarkers.flatMap((marker) => {
    const [latest, previous] = measurements.filter((item) => item.biomarkerId === marker.id && item.checked).sort(newestFirst);
    return latest ? [{ marker, latest, previous }] : [];
  });
  const outside = rows.filter(({ latest }) => ['above', 'below'].includes(rangePlace(latest)));
  const copy = async () => {
    const text = rows.map(({ marker, latest }) => `${marker.name}: ${latest.value} ${latest.unit}, ${longDate(latest.date)}`).join('\n');
    try {
      await navigator.clipboard.writeText(text);
      setToast({ text: 'Summary text copied.' });
    } catch {
      setToast({ text: 'Your browser blocked copying. Select the text and copy it instead.' });
    }
  };
  return (
    <>
      {unchecked > 0 && (
        <p className="caution">
          {count(unchecked, 'value')} not checked yet and left out. <a href="#review">Review values</a>
        </p>
      )}
      <Ticks options={sections} value={include} onChange={setInclude} />
      <div className="actions">
        <button type="button" className="button is-primary" onClick={() => setMade(true)}>
          {made ? 'Make it again' : 'Make my summary'}
        </button>
      </div>
      {made && (
        <article className="panel sheet">
          <h2>Health summary</h2>
          <p className="muted">Names, birth dates and record numbers are taken out before you share it.</p>
          {include.includes(sections[0]!) && (
            <>
              <h3>Results summary</h3>
              <ul className="bullets">
                {rows.map(({ marker, latest }) => (
                  <li key={marker.id}>
                    {marker.reportName ?? marker.name}: {latest.value} {latest.unit}, {longDate(latest.date)}
                  </li>
                ))}
              </ul>
            </>
          )}
          {include.includes(sections[1]!) && (
            <>
              <h3>Changes over time</h3>
              <ul className="bullets">
                {rows.flatMap(({ marker, latest, previous }) =>
                  previous
                    ? [
                        <li key={marker.id}>
                          {marker.name}: {previous.value} to {latest.value} {latest.unit}
                        </li>,
                      ]
                    : [],
                )}
              </ul>
            </>
          )}
          {include.includes(sections[2]!) && (
            <>
              <h3>Values outside the report's range</h3>
              {outside.length === 0 ? (
                <p>No values were flagged as outside the report's range.</p>
              ) : (
                <ul className="bullets">
                  {outside.map(({ marker, latest }) => (
                    <li key={marker.id}>
                      {marker.name}: {latest.value} {latest.unit}. {PLACE_WORDS[rangePlace(latest)]}, {rangeWords(latest)}.
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
          {include.includes(sections[3]!) && (
            <>
              <h3>Questions for your clinician</h3>
              <ul className="bullets">
                <li>What do my latest results mean for me?</li>
                <li>Which tests should be repeated, and when?</li>
              </ul>
            </>
          )}
          <div className="actions">
            <button type="button" className="button is-primary" onClick={() => setToast({ text: NO_FILES })}>
              Save as PDF
            </button>
            <button type="button" className="button" onClick={() => void copy()}>
              Copy text
            </button>
          </div>
        </article>
      )}
    </>
  );
}

function Visit() {
  const { setToast, medications, followUps } = useStore();
  const sections = ['Current medicines', "Recent checked labs outside the report's range", 'Recent visits and diagnoses', 'Open follow-ups', 'Questions for your provider'];
  const [include, setInclude] = useState(sections);
  const [reason, setReason] = useState('');
  const [agreed, setAgreed] = useState(false);
  const [made, setMade] = useState(false);
  return (
    <>
      <p className="muted">One packet for your next appointment. Unchecked values are left out, and personal identifiers are removed.</p>
      <Field label="Reason for the visit">
        <textarea className="input" rows={2} placeholder="For example, headaches for two weeks" value={reason} onChange={(event) => setReason(event.target.value)} />
      </Field>
      <Ticks options={sections} value={include} onChange={setInclude} />
      <label className="tick">
        <input type="checkbox" checked={agreed} onChange={(event) => setAgreed(event.target.checked)} />
        I understand this creates a file containing my health information.
      </label>
      <div className="actions">
        <button type="button" className="button is-primary" aria-disabled={!agreed || include.length === 0 || undefined} onClick={() => agreed && include.length > 0 && setMade(true)}>
          Make my packet
        </button>
      </div>
      {made && (
        <article className="panel sheet" role="status">
          <h2>Packet ready</h2>
          <p>
            {count(include.length, 'section')}. {count(medications.length, 'medicine')}, {count(followUps.filter((item) => item.state === 'open').length, 'open follow-up')}.
          </p>
          <div className="actions">
            <button type="button" className="button is-primary" onClick={() => setToast({ text: NO_FILES })}>
              Save packet
            </button>
          </div>
        </article>
      )}
    </>
  );
}

function MyData() {
  const { setToast } = useStore();
  const rows = [
    ['Spreadsheet (CSV)', 'Opens in Excel or Google Sheets.'],
    ['Data file (JSON)', 'For another program.'],
    ['Health record (FHIR R4)', 'The format hospitals and health apps exchange. Checked values only.'],
  ];
  return (
    <>
      <p className="muted">CSV and JSON are complete copies with your personal details in them. Keep them somewhere safe.</p>
      <ul className="rows">
        {rows.map(([name, text]) => (
          <li key={name}>
            <span className="row-name">{name}</span>
            <button type="button" className="button" aria-label={`Save ${name}`} onClick={() => setToast({ text: NO_FILES })}>
              Save
            </button>
            <span className="row-meta">{text}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
