import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react';
import { dateParts, longDate, newestFirst } from '../lab';
import type { Biomarker, Measurement } from '../types';
import { Icon } from './Icon';

interface Props {
  biomarkers: Biomarker[];
  measurements: Measurement[];
  onBiomarker: (biomarker: Biomarker) => void;
  onMeasurement: (measurement: Measurement) => void;
  /** Phones open the field from an icon and close it again. */
  onDone?: () => void;
  autoFocus?: boolean;
}

interface Hit {
  key: string;
  label: string;
  detail: string;
  words: string;
  choose: () => void;
}

const FULL_MONTH = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'];

export function SearchBox({ biomarkers, measurements, onBiomarker, onMeasurement, onDone, autoFocus = false }: Props) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const [cursor, setCursor] = useState(0);

  useEffect(() => {
    if (autoFocus) input.current?.focus();
    const shortcut = (event: globalThis.KeyboardEvent) => {
      if (event.key.toLowerCase() !== 'k' || !(event.metaKey || event.ctrlKey)) return;
      event.preventDefault();
      input.current?.focus();
      input.current?.select();
    };
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, [autoFocus]);

  const markerOf = (reading: Measurement) => biomarkers.find((item) => item.id === reading.biomarkerId);
  const all: Hit[] = [
    ...biomarkers.map((item) => {
      const count = measurements.filter((reading) => reading.biomarkerId === item.id).length;
      return {
        key: item.id,
        label: item.name,
        detail: count === 0 ? 'No results yet' : count === 1 ? '1 result' : `${count} results`,
        words: `${item.name} ${item.reportName ?? ''}`.toLowerCase(),
        choose: () => onBiomarker(item),
      };
    }),
    ...[...measurements].sort(newestFirst).map((reading) => ({
      key: reading.id,
      label: longDate(reading.date),
      detail: `${markerOf(reading)?.name}, ${reading.value} ${reading.unit}`,
      words: `${longDate(reading.date)} ${reading.date} ${FULL_MONTH[Number(reading.date.slice(5, 7)) - 1] ?? ''} ${dateParts(reading.date).day} ${markerOf(reading)?.name} ${markerOf(reading)?.reportName ?? ''}`.toLowerCase(),
      choose: () => onMeasurement(reading),
    })),
  ];
  const terms = query.toLowerCase().replace(/,/g, ' ').split(/\s+/).filter(Boolean);
  const hits = (terms.length ? all.filter((hit) => terms.every((term) => hit.words.includes(term))) : all.slice(0, biomarkers.length)).slice(0, 8);

  const close = () => {
    setOpen(false);
    setQuery('');
    setCursor(0);
    input.current?.blur();
    onDone?.();
  };
  const choose = (hit: Hit | undefined) => {
    if (!hit) return;
    hit.choose();
    close();
  };
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      setOpen(true);
      const move = event.key === 'ArrowDown' ? 1 : -1;
      setCursor((now) => (hits.length ? (now + move + hits.length) % hits.length : 0));
    } else if (event.key === 'Enter') choose(hits[cursor]);
    else if (event.key === 'Escape') close();
  };

  return (
    <div className="search">
      <label className="sr-only" htmlFor={`${id}-input`}>
        Search tests or dates
      </label>
      <Icon name="search" size={16} />
      <input
        ref={input}
        id={`${id}-input`}
        type="text"
        role="combobox"
        autoComplete="off"
        placeholder="Search tests or dates"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        aria-activedescendant={open && hits[cursor] ? `${id}-${hits[cursor].key}` : undefined}
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setCursor(0);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={onKeyDown}
      />
      {onDone && (
        <button type="button" className="icon-button" aria-label="Close search" onClick={close}>
          <Icon name="close" />
        </button>
      )}
      {open && (
        // Pressing the mouse here must not blur the field first, or the list closes before the click lands.
        <div className="search-panel" onMouseDown={(event) => event.preventDefault()}>
          <ul role="listbox" id={`${id}-list`} aria-label="Matches">
            {hits.map((hit, index) => (
              <li
                key={hit.key}
                id={`${id}-${hit.key}`}
                role="option"
                aria-selected={index === cursor}
                onClick={() => choose(hit)}
                onMouseMove={() => setCursor(index)}
              >
                <span>{hit.label}</span>
                <span>{hit.detail}</span>
              </li>
            ))}
          </ul>
          {hits.length === 0 && <p role="status">Nothing matches "{query}". Try a test name, or a month such as March.</p>}
        </div>
      )}
    </div>
  );
}
