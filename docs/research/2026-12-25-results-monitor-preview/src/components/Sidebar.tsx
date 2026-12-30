import { useId, useState } from 'react';
import { useStore } from '../store';
import { Dialog } from './Dialog';
import { Icon, type IconName } from './Icon';

interface NavItem {
  id: string;
  label: string;
  icon: IconName;
}

/** Used most days. */
const MAIN: NavItem[] = [
  { id: 'overview', label: 'Overview', icon: 'overview' },
  { id: 'results', label: 'Results', icon: 'results' },
  { id: 'medications', label: 'Medications', icon: 'medications' },
  { id: 'documents', label: 'Documents', icon: 'documents' },
  { id: 'ask', label: 'Ask', icon: 'ask' },
];
/** Used around an import or an appointment. */
const RECORDS: NavItem[] = [
  { id: 'review', label: 'Review values', icon: 'review' },
  { id: 'timeline', label: 'Timeline', icon: 'timeline' },
  { id: 'followups', label: 'Follow-ups', icon: 'followups' },
  { id: 'pinboards', label: 'Pinboards', icon: 'pin' },
  { id: 'summary', label: 'Doctor summary', icon: 'summary' },
];
/** Phones have five slots, so Documents leads the More list. Medications keeps a slot because it is used daily. */
const TABS = MAIN.filter((item) => item.id !== 'documents');
export const PAGES: { id: string; label: string }[] = [
  ...MAIN,
  ...RECORDS,
  { id: 'search', label: 'Search all records' },
  { id: 'settings', label: 'Settings' },
  { id: 'about', label: 'About Asclexis' },
];

/** The approved words (SAFETY-NOTE-WORDING). Do not shorten. */
const SAFETY_NOTE =
  "On: AI explanations of a single result need more verified support, and values you haven't checked get no explanation. New chat answers show their sources. The Results chart leaves out unchecked values. The standard safety checks always run.";

export function Wordmark() {
  return (
    <a className="wordmark" href="#overview" aria-label="Asclexis, go to Overview">
      ASCLEXIS<sup>+</sup>
    </a>
  );
}

export function SafetySwitch() {
  const { stricter, setStricter } = useStore();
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
        onClick={() => setStricter(!stricter)}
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

function NavLinks({ items, screen }: { items: NavItem[]; screen: string }) {
  return (
    <>
      {items.map((item) => (
        <li key={item.id}>
          <a href={`#${item.id}`} aria-current={screen === item.id ? 'page' : undefined}>
            <Icon name={item.icon} />
            {item.label}
          </a>
        </li>
      ))}
    </>
  );
}

export function Sidebar({ screen }: { screen: string }) {
  const { setSheet } = useStore();
  return (
    <div className="rail">
      <Wordmark />
      <nav aria-label="Main">
        <ul>
          <NavLinks items={MAIN} screen={screen} />
        </ul>
        <ul aria-label="Records and care">
          <NavLinks items={RECORDS} screen={screen} />
        </ul>
      </nav>
      <SafetySwitch />
      <button type="button" className="profile" onClick={() => setSheet({ kind: 'profile' })}>
        <Icon name="person" />
        My Health Profile
      </button>
      <p className="edu">Educational only, not medical advice. Your records stay on this device.</p>
    </div>
  );
}

export function TabBar({ screen }: { screen: string }) {
  const { setSheet } = useStore();
  const inMore = !TABS.some((item) => item.id === screen);
  return (
    <nav className="tabs" aria-label="Main">
      <ul>
        <NavLinks items={TABS} screen={screen} />
        <li>
          <button type="button" onClick={() => setSheet({ kind: 'more' })} aria-current={inMore ? 'true' : undefined}>
            <Icon name="more" />
            More
          </button>
        </li>
      </ul>
    </nav>
  );
}

export function MoreSheet({ screen }: { screen: string }) {
  const { setSheet } = useStore();
  const documents = MAIN.filter((item) => item.id === 'documents');
  return (
    <Dialog title="More" onClose={() => setSheet(null)}>
      <ul className="more">
        <NavLinks items={[...documents, ...RECORDS]} screen={screen} />
        <li>
          <button type="button" onClick={() => setSheet({ kind: 'profile' })}>
            <Icon name="person" />
            Profile, settings and lock
          </button>
        </li>
      </ul>
    </Dialog>
  );
}

export function ProfileSheet() {
  const { setSheet, theme, setTheme } = useStore();
  return (
    <Dialog title="My Health Profile" onClose={() => setSheet(null)}>
      <button type="button" className="button" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>
        {theme === 'dark' ? 'Use light version' : 'Use dark version'}
      </button>
      <ul className="more">
        <li>
          <a href="#settings">Settings</a>
        </li>
        <li>
          <a href="#about">About Asclexis</a>
        </li>
      </ul>
      <a className="button is-primary" href="#lock">
        Lock now
      </a>
    </Dialog>
  );
}
