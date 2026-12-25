import { Page } from '../components/Page';
import { RangeBadge } from '../components/RangeBadge';
import { longDate, newestFirst, rangePlace } from '../lab';
import type { Biomarker, Measurement, Medication } from '../types';

interface Props {
  biomarkers: Biomarker[];
  measurements: Measurement[];
  nextDose: Medication;
}

export function Overview({ biomarkers, measurements, nextDose }: Props) {
  const waiting = measurements.filter((item) => !item.checked).length;
  const latest = biomarkers.flatMap((biomarker) => {
    const [reading] = measurements.filter((item) => item.biomarkerId === biomarker.id).sort(newestFirst);
    return reading ? [{ biomarker, reading }] : [];
  });
  return (
    <Page title="Overview">
      <section className="panel lead">
        <h2>
          {waiting === 0 ? 'Every value is checked' : waiting === 1 ? '1 value to check' : `${waiting} values to check`}
        </h2>
        <p>
          {waiting === 0
            ? 'Nothing is waiting for you.'
            : 'The app read these from your reports. Compare each one with the page it came from.'}
        </p>
        <a className="button is-primary" href={waiting ? '#review' : '#results'}>
          {waiting ? 'Review values' : 'See results'}
        </a>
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
        <ul className="rows">
          <li>
            <span className="row-name">{nextDose.name}</span>
            <a className="button" href="#medications">
              Open medications
            </a>
            <span className="row-meta">
              {nextDose.dose}. {nextDose.next}
            </span>
          </li>
        </ul>
      </section>
    </Page>
  );
}
