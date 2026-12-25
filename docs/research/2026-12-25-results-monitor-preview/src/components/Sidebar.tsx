import { useId, useState } from 'react';
import { Icon, type IconName } from './Icon';

export type Screen = 'overview' | 'results' | 'medications' | 'documents' | 'ask' | 'review';

const NAV: { id: Screen; label: string; icon: IconName }[] = [
  { id: 'overview', label: 'Overview', icon: 'overview' },
  { id: 'results', label: 'Results', icon: 'results' },
  { id: 'medications', label: 'Medications', icon: 'medications' },
  { id: 'documents', label: 'Documents', icon: 'documents' },
  { id: 'ask', label: 'Ask', icon: 'ask' },
];
/** Phones have five slots, so Documents moves into More. Medications keeps a slot because it is used daily. */
const TABS = NAV.filter((item) => item.id !== 'documents');

/** The approved words (SAFETY-NOTE-WORDING). Do not shorten. */
const SAFETY_NOTE =
  "On: AI explanations of a single result need more verified support, and values you haven't checked get no explanation. New chat answers show their sources. The Results chart leaves out unchecked values. The standard safety checks always run.";

interface NavProps {
  screen: Screen;
  onMore: () => void;
}

export interface SafetyProps {
  stricter: boolean;
  onStricter: (on: boolean) => void;
}

export function Wordmark() {
  return (
    <a className="wordmark" href="#overview" aria-label="Asclexis, go to Overview">
      ASCLEXIS<sup>+</sup>
    </a>
  );
}

export function SafetySwitch({ stricter, onStricter }: SafetyProps) {
  const id = useId();
  const [open, setOpen] = useState(false);
  return (
    <div className="safety">
      <span id={`${id}-label`}>Stricter safety mode</span>
      <button
        type="button"
        role="switch"
        className="switch"
        aria-checked={stricter}
        aria-labelledby={`${id}-label`}
        onClick={() => onStricter(!stricter)}
      />
      <button type="button" className="safety-info" aria-expanded={open} aria-controls={`${id}-note`} onClick={() => setOpen(!open)}>
        <Icon name="info" />
        <span>What this changes</span>
      </button>
      <p id={`${id}-note`} hidden={!open}>
        {SAFETY_NOTE}
      </p>
    </div>
  );
}

export function Sidebar({ screen, onMore, ...safety }: NavProps & SafetyProps) {
  return (
    <div className="rail">
      <Wordmark />
      <nav aria-label="Main">
        <ul>
          {NAV.map((item) => (
            <li key={item.id}>
              <a href={`#${item.id}`} aria-current={screen === item.id ? 'page' : undefined}>
                <Icon name={item.icon} />
                {item.label}
              </a>
            </li>
          ))}
          <li>
            <button type="button" onClick={onMore}>
              <Icon name="more" />
              More
            </button>
          </li>
        </ul>
      </nav>
      <SafetySwitch {...safety} />
    </div>
  );
}

export function TabBar({ screen, onMore }: NavProps) {
  const inMore = screen === 'documents' || screen === 'review';
  return (
    <nav className="tabs" aria-label="Main">
      <ul>
        {TABS.map((item) => (
          <li key={item.id}>
            <a href={`#${item.id}`} aria-current={screen === item.id ? 'page' : undefined}>
              <Icon name={item.icon} />
              {item.label}
            </a>
          </li>
        ))}
        <li>
          <button type="button" onClick={onMore} aria-current={inMore ? 'true' : undefined}>
            <Icon name="more" />
            More
          </button>
        </li>
      </ul>
    </nav>
  );
}
