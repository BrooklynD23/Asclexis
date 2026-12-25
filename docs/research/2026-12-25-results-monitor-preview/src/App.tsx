import { useEffect, useRef, useState } from 'react';
import { Dialog } from './components/Dialog';
import { Icon } from './components/Icon';
import { Page } from './components/Page';
import { SafetySwitch, Sidebar, TabBar, Wordmark, type Screen } from './components/Sidebar';
import { SearchBox } from './components/SearchBox';
import { BIOMARKERS, MEASUREMENTS, MEDICATIONS } from './data';
import { longDate } from './lab';
import { Medications } from './screens/Medications';
import { Overview } from './screens/Overview';
import { Results } from './screens/Results';
import { Review } from './screens/Review';
import type { BiomarkerId, LightMode, SaveState } from './types';

const SCREENS: Screen[] = ['overview', 'results', 'medications', 'documents', 'ask', 'review'];
const TITLES: Record<Screen, string> = {
  overview: 'Overview',
  results: 'Results',
  medications: 'Medications',
  documents: 'Documents',
  ask: 'Ask',
  review: 'Review values',
};
/** Preview-only: lets the reader see the states a happy path hides. */
const SCENES = { ready: 'Everything working', loading: 'Still loading', error: 'Results fail to load', saves: 'Saving fails', empty: 'No results yet' };
type Scene = keyof typeof SCENES;

const readScreen = (): Screen => SCREENS.find((id) => `#${id}` === window.location.hash) ?? 'results';
const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));

export function App() {
  const [screen, setScreen] = useState(readScreen);
  const [scene, setScene] = useState<Scene>('ready');
  const [measurements, setMeasurements] = useState(MEASUREMENTS);
  const [selected, setSelected] = useState<BiomarkerId>('glucose');
  const [openId, setOpenId] = useState<string | null>(null);
  const [light, setLight] = useState<LightMode>('glow');
  const [stricter, setStricter] = useState(false);
  const [saves, setSaves] = useState<Record<string, SaveState>>({});
  const [logged, setLogged] = useState<Record<string, string>>({});
  const [toast, setToast] = useState<{ text: string; undo?: () => void } | null>(null);
  const [more, setMore] = useState(false);
  const [searching, setSearching] = useState(false);
  const sceneNow = useRef(scene);
  sceneNow.current = scene;

  useEffect(() => {
    const follow = () => {
      setScreen(readScreen());
      setMore(false);
      setSearching(false);
      document.querySelector('.center')?.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', follow);
    return () => window.removeEventListener('hashchange', follow);
  }, []);
  useEffect(() => {
    document.documentElement.dataset.light = light;
  }, [light]);
  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(null), 7000);
    return () => clearTimeout(timer);
  }, [toast]);

  const mark = (ids: string[], state: SaveState) =>
    setSaves((old) => ({ ...old, ...Object.fromEntries(ids.map((id) => [id, state])) }));

  const check = async (ids: string[], checked: boolean) => {
    mark(ids, 'saving');
    await wait(450);
    if (sceneNow.current === 'saves') {
      mark(ids, 'failed');
      return;
    }
    mark(ids, 'idle');
    setMeasurements((old) => old.map((item) => (ids.includes(item.id) ? { ...item, checked } : item)));
    const only = ids.length === 1 ? measurements.find((item) => item.id === ids[0]) : undefined;
    const what = only ? `${longDate(only.date)}, ${only.value} ${only.unit}` : `${ids.length} values`;
    setToast({
      text: checked ? `Saved. ${what} checked by you.` : `Saved. ${what} not checked.`,
      undo: () => void check(ids, !checked),
    });
  };

  const logDose = async (id: string, kind: 'taken' | 'skipped') => {
    await wait(450);
    if (sceneNow.current === 'saves') return false;
    const name = MEDICATIONS.find((item) => item.id === id)?.name ?? '';
    setLogged((old) => ({ ...old, [id]: `Logged as ${kind} today, 12:04` }));
    setToast({ text: `Saved. ${name} logged as ${kind}, 12:04.` });
    return true;
  };

  const select = (id: BiomarkerId) => {
    setSelected(id);
    setOpenId(null);
  };
  const shown = scene === 'empty' ? [] : measurements;
  const safety = { stricter, onStricter: setStricter };
  const nav = { screen, onMore: () => setMore(true) };

  return (
    <div className="frame">
      <div className="preview-bar">
        <span>Sample data</span>
        <label>
          Show{' '}
          <select value={scene} onChange={(event) => setScene(event.target.value as Scene)}>
            {Object.entries(SCENES).map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="app">
        <Sidebar {...nav} {...safety} />
        <div className="topbar">
          {searching ? (
            <SearchBox
              autoFocus
              biomarkers={BIOMARKERS}
              measurements={shown}
              onBiomarker={(item) => {
                select(item.id);
                window.location.hash = 'results';
              }}
              onMeasurement={(item) => {
                setSelected(item.biomarkerId);
                setOpenId(item.id);
                window.location.hash = 'results';
              }}
              onDone={() => setSearching(false)}
            />
          ) : (
            <>
              <Wordmark />
              <button type="button" className="icon-button" aria-label="Search" onClick={() => setSearching(true)}>
                <Icon name="search" />
              </button>
            </>
          )}
        </div>
        <main className={`center is-${screen}`} tabIndex={-1}>
          <div className="phone-safety">
            <SafetySwitch {...safety} />
          </div>
          {screen === 'results' && (
            <Results
              biomarkers={BIOMARKERS}
              measurements={shown}
              selected={selected}
              openId={openId}
              load={scene === 'loading' || scene === 'error' ? scene : 'ready'}
              saves={saves}
              light={light}
              stricter={stricter}
              onSelect={select}
              onOpen={setOpenId}
              onCheck={(id, checked) => void check([id], checked)}
              onLight={setLight}
              onRetry={() => setScene('ready')}
            />
          )}
          {screen === 'overview' && <Overview biomarkers={BIOMARKERS} measurements={shown} nextDose={MEDICATIONS[0]!} />}
          {screen === 'medications' && <Medications medications={MEDICATIONS} logged={logged} onLog={logDose} />}
          {screen === 'review' && (
            <Review biomarkers={BIOMARKERS} measurements={shown} saves={saves} onCheck={(ids, checked) => void check(ids, checked)} />
          )}
          {(screen === 'documents' || screen === 'ask') && (
            <Page title={TITLES[screen]}>
              <section className="panel lead">
                <h2>Not drawn in this preview</h2>
                <p>{TITLES[screen]} keeps the layout it has today. It gets this look once you approve the direction.</p>
                <a className="button" href="#results">
                  Back to Results
                </a>
              </section>
            </Page>
          )}
        </main>
        <div className="phone-foot">
          <TabBar {...nav} />
        </div>
        <div className="toast-slot" role="status">
          {toast && (
            <div className="toast">
              <span>{toast.text}</span>
              {toast.undo && (
                <button
                  type="button"
                  className="link"
                  onClick={() => {
                    toast.undo?.();
                    setToast(null);
                  }}
                >
                  Undo
                </button>
              )}
            </div>
          )}
        </div>
      </div>

      {more && (
        <Dialog title="More" onClose={() => setMore(false)}>
          <ul className="more">
            <li>
              <a href="#review">Review values</a>
            </li>
            <li>
              <a href="#documents">Documents</a>
            </li>
          </ul>
          <p>Timeline, Pinboards, Follow-ups, Doctor summary and Settings also live here. They are not in this preview.</p>
          <form method="dialog">
            <button className="button">Close</button>
          </form>
        </Dialog>
      )}
    </div>
  );
}
