import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react';
import { count, dateParts, longDate, newestFirst } from '../lab';
import { useStore } from '../store';
import { Icon } from './Icon';
import { PAGES } from './Sidebar';

interface Props {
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

/** One box for tests, dates, pages and actions. Its last line searches the text of every record. */
export function SearchBox({ onDone, autoFocus = false }: Props) {
  const { biomarkers, measurements, select, showMeasurement, go } = useStore();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const [cursor, setCursor] = useState(0);

  useEffect(() => {
    if (autoFocus) input.current?.focus();
    const shortcut = (event: globalThis.KeyboardEvent) => {
      if (event.key.toLowerCase() !== 'k' || !(event.metaKey || event.ctrlKey) || !input.current?.offsetParent) return;
      event.preventDefault();
      input.current.focus();
      input.current.select();
    };
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, [autoFocus]);

  const all: Hit[] = [
    ...biomarkers.map((item) => {
      const found = measurements.filter((reading) => reading.biomarkerId === item.id).length;
      return {
        key: item.id,
        label: item.name,
        detail: found === 0 ? 'No results yet' : count(found, 'result'),
        words: `${item.name} ${item.reportName ?? ''}`.toLowerCase(),
        choose: () => {
          select(item.id);
          go('results');
        },
      };
    }),
    ...[
      { id: 'documents', label: 'Import a document' },
      { id: 'medications', label: 'Log a dose' },
    ].map((action) => ({ key: `do-${action.id}`, label: action.label, detail: 'Action', words: action.label.toLowerCase(), choose: () => go(action.id) })),
    ...PAGES.map((page) => ({ key: `page-${page.id}`, label: page.label, detail: 'Page', words: page.label.toLowerCase(), choose: () => go(page.id) })),
    ...[...measurements].sort(newestFirst).map((reading) => {
      const marker = biomarkers.find((item) => item.id === reading.biomarkerId);
      const { month = 0, day = '' } = reading.date ? { month: Number(reading.date.slice(5, 7)), day: dateParts(reading.date).day } : {};
      return {
        key: reading.id,
        label: longDate(reading.date),
        detail: `${marker?.name}, ${reading.value} ${reading.unit}`,
        words: `${longDate(reading.date)} ${reading.date ?? ''} ${FULL_MONTH[month - 1] ?? ''} ${day} ${marker?.name} ${marker?.reportName ?? ''}`.toLowerCase(),
        choose: () => showMeasurement(reading),
      };
    }),
  ];
  const terms = query.toLowerCase().replace(/,/g, ' ').split(/\s+/).filter(Boolean);
  const matches = (terms.length ? all.filter((hit) => terms.every((term) => hit.words.includes(term))) : all).slice(0, 6);
  const text = query.trim();
  const hits: Hit[] = text
    ? [...matches, { key: 'everywhere', label: `Search all records for "${text}"`, detail: '', words: '', choose: () => go(`search/${encodeURIComponent(text)}`) }]
    : matches;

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
        Search tests, dates or pages
      </label>
      <Icon name="search" size={16} />
      <input
        ref={input}
        id={`${id}-input`}
        type="text"
        role="combobox"
        autoComplete="off"
        placeholder="Search tests, dates or pages"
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
        </div>
      )}
    </div>
  );
}
