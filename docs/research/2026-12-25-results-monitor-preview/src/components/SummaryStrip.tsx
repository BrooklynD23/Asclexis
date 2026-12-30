import { newestFirst } from '../lab';
import type { Biomarker, BiomarkerId, Measurement } from '../types';

interface Props {
  biomarkers: Biomarker[];
  measurements: Measurement[];
  selected: BiomarkerId;
  onSelect: (id: BiomarkerId) => void;
}

/** The latest value of each test on the dial that has one. Tapping one turns the dial. */
export function SummaryStrip({ biomarkers, measurements, selected, onSelect }: Props) {
  const latest = biomarkers.flatMap((biomarker) => {
    const [reading] = measurements.filter((item) => item.biomarkerId === biomarker.id).sort(newestFirst);
    return reading ? [{ biomarker, reading }] : [];
  });
  return (
    <ul className="strip" aria-label="Latest values" style={{ '--columns': latest.length } as React.CSSProperties}>
      {latest.map(({ biomarker, reading }) => (
        <li key={biomarker.id}>
          <button type="button" aria-pressed={biomarker.id === selected} onClick={() => onSelect(biomarker.id)}>
            <span className="strip-name">{biomarker.name}</span>
            <span>
              <span className="value value-sm">{reading.value}</span> <span className="unit">{reading.unit}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
