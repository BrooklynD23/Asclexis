import { useState } from 'react';
import { AllTests } from './components/AllTests';
import { Icon } from './components/Icon';
import { MoreSheet, ProfileSheet, SafetySwitch, Sidebar, TabBar, Wordmark } from './components/Sidebar';
import { SearchBox } from './components/SearchBox';
import { EditSheet, PinSheet, SourceSheet } from './components/ValueSheets';
import { About } from './screens/About';
import { Ask } from './screens/Ask';
import { Compare } from './screens/Compare';
import { Documents } from './screens/Documents';
import { Medications } from './screens/Medications';
import { Overview } from './screens/Overview';
import { FollowUps, Pinboards, SearchRecords, Timeline } from './screens/Records';
import { Results } from './screens/Results';
import { Review } from './screens/Review';
import { Settings } from './screens/Settings';
import { Summary } from './screens/Summary';
import { Welcome } from './screens/Welcome';
import { SCENES, StoreProvider, useStore, type Scene } from './store';

function Screen({ name, arg }: { name: string; arg?: string }) {
  switch (name) {
    case 'overview':
      return <Overview />;
    case 'medications':
      return <Medications key={arg} arg={arg} />;
    case 'documents':
      return <Documents />;
    case 'ask':
      return <Ask />;
    case 'review':
      return <Review />;
    case 'timeline':
      return <Timeline />;
    case 'followups':
      return <FollowUps />;
    case 'pinboards':
      return <Pinboards key={arg} arg={arg} />;
    case 'summary':
      return <Summary />;
    case 'search':
      return <SearchRecords key={arg} arg={arg} />;
    case 'settings':
      return <Settings arg={arg} />;
    case 'about':
      return <About />;
    default:
      return <Results />;
  }
}

function Sheets({ screen }: { screen: string }) {
  const { sheet, setSheet, measurements } = useStore();
  if (!sheet) return null;
  if (!('id' in sheet)) {
    if (sheet.kind === 'more') return <MoreSheet screen={screen} />;
    return sheet.kind === 'profile' ? <ProfileSheet /> : <AllTests onClose={() => setSheet(null)} />;
  }
  if (sheet.kind === 'pin') return <PinSheet label={sheet.id} />;
  const reading = measurements.find((item) => item.id === sheet.id);
  if (!reading) return null;
  return sheet.kind === 'source' ? <SourceSheet reading={reading} /> : <EditSheet reading={reading} />;
}

function PreviewBar({ screen }: { screen: string }) {
  const { scene, setScene } = useStore();
  return (
    <div className="preview-bar">
      <a href={screen === 'compare' ? '#results' : '#compare'}>{screen === 'compare' ? 'Back to preview' : 'Compare with today'}</a>
      <label>
        <span className="preview-label">Show</span>
        <select aria-label="Show a state" value={scene} onChange={(event) => setScene(event.target.value as Scene)}>
          {Object.entries(SCENES).map(([id, label]) => (
            <option key={id} value={id}>
              {label}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}

function Toast() {
  const { toast, setToast } = useStore();
  return (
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
  );
}

function Shell() {
  const { route } = useStore();
  const [searching, setSearching] = useState(false);
  const [screen = 'results', arg] = route.split('/');
  if (screen === 'compare') {
    return (
      <div className="frame">
        <PreviewBar screen={screen} />
        <Compare />
      </div>
    );
  }
  if (screen === 'lock' || screen === 'setup' || screen === 'recover') {
    return (
      <div className="frame">
        <PreviewBar screen={screen} />
        <Welcome key={screen} mode={screen} />
      </div>
    );
  }
  return (
    <div className="frame">
      <PreviewBar screen={screen} />
      <div className="app">
        <Sidebar screen={screen} />
        <div className="topbar">
          {searching ? (
            <SearchBox autoFocus onDone={() => setSearching(false)} />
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
            <SafetySwitch />
          </div>
          <Screen name={screen} arg={arg} />
        </main>
        <div className="phone-foot">
          <TabBar screen={screen} />
          <p>Educational only, not medical advice.</p>
        </div>
        <Toast />
      </div>
      <Sheets screen={screen} />
    </div>
  );
}

export const App = () => (
  <StoreProvider>
    <Shell />
  </StoreProvider>
);
