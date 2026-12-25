import { Page } from '../components/Page';
import { RangeBadge } from '../components/RangeBadge';
import { count, longDate, newestFirst, rangePlace } from '../lab';
import { useStore } from '../store';

const FIRST_STEPS = [
  { title: 'Import', text: 'Add a lab report as a PDF or a photo. It stays on this device.', link: 'Import a report', to: '#documents' },
  { title: 'Review values', text: 'Compare the numbers the app read with your report.', link: 'Review values', to: '#review' },
  { title: 'See results', text: 'Read what each test measures and how it has changed.', link: 'See results', to: '#results' },
];

export function Overview() {
  const { biomarkers, measurements, documents, medications, followUps, favourites } = useStore();
  if (documents.length === 0) {
    return (
      <Page title="Overview">
        <ol className="steps" aria-label="First steps">
          {FIRST_STEPS.map((step, index) => (
            <li key={step.title} className={index === 0 ? 'panel lead' : undefined}>
              <h2>
                {index + 1}. {step.title}
              </h2>
              <p>{step.text}</p>
              {index === 0 && (
                <a className="button is-primary" href={step.to}>
                  {step.link}
                </a>
              )}
            </li>
          ))}
        </ol>
      </Page>
    );
  }
  const waiting = measurements.filter((item) => !item.checked).length;
  const stuck = documents.filter((item) => item.status !== 'ready').length;
  const open = followUps.filter((item) => item.state === 'open');
  const nextDose = medications[0];
  const latest = favourites.flatMap((id) => {
    const biomarker = biomarkers.find((item) => item.id === id);
    const [reading] = measurements.filter((item) => item.biomarkerId === id).sort(newestFirst);
    return biomarker && reading ? [{ biomarker, reading }] : [];
  });
  return (
    <Page
      title="Overview"
      action={
        <a className="button" href="#documents">
          Import a report
        </a>
      }
    >
      <section className="panel lead">
        <h2>{waiting === 0 ? 'Every value is checked' : `${count(waiting, 'value')} to check`}</h2>
        <p>
          {waiting === 0
            ? 'Nothing is waiting for you.'
            : 'The app read these from your reports. Compare each one with the page it came from.'}
        </p>
        <a className="button is-primary" href={waiting ? '#review' : '#results'}>
          {waiting ? 'Review values' : 'See results'}
        </a>
        {stuck > 0 && (
          <p>
            {count(stuck, 'document needs', 'documents need')} attention. <a href="#documents">Open documents</a>
          </p>
        )}
      </section>
      <section aria-labelledby="latest">
        <h2 id="latest">Latest results</h2>
        <ul className="rows">
          {latest.map(({ biomarker, reading }) => (
            <li key={biomarker.id}>
              <span className="row-name">{biomarker.name}</span>
              <span className="row-value">
                <span className="value">{reading.value}</span> <span className="unit">{reading.unit}</span>
              </span>
              <span className="row-meta">{longDate(reading.date)}</span>
              <RangeBadge place={rangePlace(reading)} />
            </li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="dose">
        <h2 id="dose">Next dose</h2>
        {nextDose ? (
          <ul className="rows">
            <li>
              <span className="row-name">{nextDose.name}</span>
              <a className="button" href="#medications">
                Open medications
              </a>
              <span className="row-meta">
                {nextDose.amount} {nextDose.unit}. {nextDose.next}
              </span>
            </li>
          </ul>
        ) : (
          <p className="muted">No dose is scheduled.</p>
        )}
      </section>
      {open.length > 0 && (
        <section aria-labelledby="follow">
          <h2 id="follow">Follow-ups</h2>
          <ul className="rows">
            {open.map((item) => (
              <li key={item.id}>
                <span className="row-name">{item.title}</span>
                <a className="button" href="#followups">
                  Open
                </a>
                <span className="row-meta">{item.due ? `By ${longDate(item.due)}` : 'No date in the note'}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </Page>
  );
}
