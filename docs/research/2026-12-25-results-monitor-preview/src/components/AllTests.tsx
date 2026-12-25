import { useState } from 'react';
import { count, newestFirst, rangePlace } from '../lab';
import { useStore } from '../store';
import type { Group } from '../types';
import { Choice } from './controls';
import { Dialog } from './Dialog';
import { RangeBadge } from './RangeBadge';

const GROUPS = [
  ['All', 'All'],
  ['CBC', 'Blood cells (CBC)'],
  ['CMP', 'Body chemistry (CMP)'],
  ['Lipids', 'Cholesterol (Lipids)'],
  ['Thyroid', 'Thyroid'],
] as const;

/** Every test the person has, however many. The dial holds the five they look at most. */
export function AllTests({ onClose }: { onClose: () => void }) {
  const { biomarkers, measurements, favourites, setFavourites, select, setToast } = useStore();
  const [group, setGroup] = useState<'All' | Group>('All');
  const [words, setWords] = useState('');
  const [swapping, setSwapping] = useState<string | null>(null);
  const [together, setTogether] = useState(false);

  const rows = biomarkers
    .filter((item) => group === 'All' || item.group === group)
    .filter((item) => `${item.name} ${item.reportName ?? ''}`.toLowerCase().includes(words.trim().toLowerCase()))
    .map((item) => ({ item, latest: measurements.filter((m) => m.biomarkerId === item.id).sort(newestFirst)[0] }));
  const unchecked = rows.filter(({ latest }) => latest && !latest.checked);
  const placed = rows.flatMap(({ item, latest }) => (latest ? [{ item, latest, place: rangePlace(latest) }] : []));
  const outside = placed.filter(({ place }) => place === 'above' || place === 'below');
  const incoming = biomarkers.find((item) => item.id === swapping);

  if (incoming) {
    return (
      <Dialog title={`Put ${incoming.name.toLowerCase()} on the dial`} onClose={onClose}>
        <p>The dial holds five. Which one should it replace? Nothing is deleted.</p>
        <div className="stack">
          {favourites.map((id) => (
            <button
              key={id}
              type="button"
              className="button"
              onClick={() => {
                setFavourites(favourites.map((old) => (old === id ? incoming.id : old)));
                select(incoming.id);
                setToast({ text: `${incoming.name} is on the dial.`, undo: () => setFavourites(favourites) });
                onClose();
              }}
            >
              {biomarkers.find((item) => item.id === id)?.name}
            </button>
          ))}
        </div>
        <button type="button" className="link" onClick={() => setSwapping(null)}>
          Back to all tests
        </button>
      </Dialog>
    );
  }
  return (
    <Dialog title="All tests" onClose={onClose} wide>
      <input
        type="search"
        className="input"
        aria-label="Find a test"
        placeholder="Find a test, by everyday or lab name"
        value={words}
        onChange={(event) => setWords(event.target.value)}
      />
      <Choice
        chips
        label="Group"
        options={GROUPS}
        value={group}
        onChange={(next) => {
          setGroup(next);
          setTogether(false);
        }}
      />
      {group !== 'All' && placed.length > 0 && (
        <div className="together">
          {!together && (
            <button type="button" className="button" onClick={() => setTogether(true)}>
              Explain this group together
            </button>
          )}
          {together && unchecked.length > 0 && (
            <p role="status">
              Check {count(unchecked.length, 'number')} in this group first. <a href="#review">Review values</a>
            </p>
          )}
          {together && unchecked.length === 0 && (
            <p role="status">
              Sample text. In the app, AI on this device writes this. {placed.length - outside.length} of {placed.length} latest results sit inside your reports'
              ranges.{' '}
              {outside.length > 0 && `Outside: ${outside.map(({ item }) => item.name).join(', ')}. `}
              Your healthcare provider can tell you what they mean together.
            </p>
          )}
        </div>
      )}
      <ul className="tests">
        {rows.map(({ item, latest }) => (
          <li key={item.id}>
            <button
              type="button"
              className="test"
              onClick={() => {
                select(item.id);
                onClose();
              }}
            >
              <span className="row-name">{item.name}</span>
              <span className="row-meta">{item.reportName ? `${item.reportName} on reports` : item.group}</span>
              {latest ? (
                <>
                  <span className="test-value">
                    <span className="value value-sm">{latest.value}</span> <span className="unit">{latest.unit}</span>
                  </span>
                  <RangeBadge place={rangePlace(latest)} />
                </>
              ) : (
                <span className="test-value row-meta">No results yet</span>
              )}
            </button>
            {favourites.includes(item.id) ? (
              <span className="on-dial">On the dial</span>
            ) : (
              <button type="button" className="link on-dial" onClick={() => setSwapping(item.id)} aria-label={`Put ${item.name} on the dial`}>
                Put on dial
              </button>
            )}
          </li>
        ))}
      </ul>
      {rows.length === 0 && <p role="status">No test matches. Try the name as printed on your report.</p>}
    </Dialog>
  );
}
