import { changeWords, flagDisagrees, longDate, newestFirst, rangePlace, rangeWords } from '../lab';
import type { Biomarker, Measurement } from '../types';
import { Icon } from './Icon';
import { RangeBadge } from './RangeBadge';

interface Props {
  biomarker: Biomarker;
  readings: Measurement[];
}

/** The answer comes before the chart: what this is, where the number sits, and which way it moved. */
export function ResultAnswer({ biomarker, readings }: Props) {
  const [latest, previous] = [...readings].sort(newestFirst);
  return (
    <section className="answer" aria-label={`Your latest ${biomarker.name.toLowerCase()} result`}>
      <h2>{biomarker.name}</h2>
      {latest ? (
        <>
          <RangeBadge place={rangePlace(latest)} />
          <p>
            Tested {longDate(latest.date)}.{' '}
            {previous && (
              <span className="change">
                {latest.value !== previous.value && <Icon name={latest.value > previous.value ? 'up' : 'down'} size={15} />}
                {changeWords(latest, previous)}.
              </span>
            )}
          </p>
          {flagDisagrees(latest) && (
            <p className="caution">
              The flag printed on your report and the printed range disagree for this value. Ask your clinician or the lab
              which applies.
            </p>
          )}
        </>
      ) : (
        <p>None of your reports has this test yet. Import one that does and it appears here.</p>
      )}
    </section>
  );
}

/** The slower reading: what the test measures and what the range means. On phones it follows the chart. */
export function ResultAbout({ biomarker, readings, medicines }: Props & { medicines: string[] }) {
  const [latest] = [...readings].sort(newestFirst);
  const place = latest && rangePlace(latest);
  return (
    <div className="about">
      <p>
        {biomarker.about ?? 'The app has no description of this test yet.'}
        {biomarker.reportName && ` ${latest ? 'Your report calls' : 'Lab reports call'} it ${biomarker.reportName}.`}
      </p>
      {latest && place !== 'none' && <p>The range printed on your report is {rangeWords(latest)}.</p>}
      {(place === 'above' || place === 'below') && (
        <p>Being outside the range is not a diagnosis. Your healthcare provider can tell you what it means for you.</p>
      )}
      {medicines.length > 0 && <p>Medicines you were taking on that date: {medicines.join(', ')}.</p>}
      {latest && !latest.checked && <p>You have not checked this number against your report yet.</p>}
    </div>
  );
}
