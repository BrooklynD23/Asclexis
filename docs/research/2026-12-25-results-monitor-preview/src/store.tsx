import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { BIOMARKERS, DOCUMENTS, FIRST_FAVOURITES, FOLLOW_UPS, MEASUREMENTS, MEDICATIONS, PINBOARDS } from './data';
import { count, longDate } from './lab';
import type { LightMode, Measurement, SaveState, Theme } from './types';

/** Preview only: lets the reader see the states a happy path hides. */
export const SCENES = {
  ready: 'Everything working',
  loading: 'Still loading',
  error: 'Results fail to load',
  saves: 'Saving fails',
  withheld: 'No safe explanation',
  override: 'Privacy override on',
  empty: 'New user, no data',
};
export type Scene = keyof typeof SCENES;
/** A window over whatever screen the reader is on. */
export type Sheet = { kind: 'source' | 'edit' | 'pin'; id: string } | { kind: 'more' | 'profile' | 'tests' };

const go = (hash: string) => {
  window.location.hash = hash;
};
const readRoute = () => window.location.hash.slice(1) || 'results';

function useAppState() {
  const [route, setRoute] = useState(readRoute);
  const [scene, setScene] = useState<Scene>('ready');
  const [theme, setTheme] = useState<Theme>('dark');
  const [light, setLight] = useState<LightMode>('glow');
  const [stricter, setStricter] = useState(false);
  const [measurements, setMeasurements] = useState(MEASUREMENTS);
  const [favourites, setFavourites] = useState(FIRST_FAVOURITES);
  const [documents, setDocuments] = useState(DOCUMENTS);
  const [medications, setMedications] = useState(MEDICATIONS);
  const [followUps, setFollowUps] = useState(FOLLOW_UPS);
  const [pinboards, setPinboards] = useState(PINBOARDS);
  const [selected, setSelected] = useState('glucose');
  const [openId, setOpenId] = useState<string | null>(null);
  const [saves, setSaves] = useState<Record<string, SaveState>>({});
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [toast, setToast] = useState<{ text: string; undo?: () => void } | null>(null);
  const sceneNow = useRef(scene);
  sceneNow.current = scene;

  useEffect(() => {
    const follow = () => {
      setRoute(readRoute());
      setSheet(null);
      document.querySelector('.center')?.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', follow);
    return () => window.removeEventListener('hashchange', follow);
  }, []);
  useEffect(() => {
    document.documentElement.dataset.light = light;
    document.documentElement.dataset.theme = theme;
  }, [light, theme]);
  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(null), 7000);
    return () => clearTimeout(timer);
  }, [toast]);

  /** Every save in the preview goes through here, so "Saving fails" reaches all of them. Resolves false on failure. */
  const save = useCallback(async (apply: () => void, done?: string, undo?: () => void) => {
    await new Promise((resolve) => setTimeout(resolve, 350));
    if (sceneNow.current === 'saves') return false;
    apply();
    if (done) setToast({ text: `Saved. ${done}`, undo });
    return true;
  }, []);

  const check = async (ids: string[], checked: boolean) => {
    const mark = (state: SaveState) => setSaves((old) => ({ ...old, ...Object.fromEntries(ids.map((id) => [id, state])) }));
    mark('saving');
    const only = ids.length === 1 ? measurements.find((item) => item.id === ids[0]) : undefined;
    const what = only ? `${longDate(only.date)}, ${only.value} ${only.unit}` : count(ids.length, 'value');
    const saved = await save(
      () => setMeasurements((old) => old.map((item) => (ids.includes(item.id) ? { ...item, checked } : item))),
      checked ? `${what} checked by you.` : `${what} not checked.`,
      () => void check(ids, !checked),
    );
    mark(saved ? 'idle' : 'failed');
  };
  const correct = (id: string, change: Partial<Measurement>) =>
    save(
      () => setMeasurements((old) => old.map((item) => (item.id === id ? { ...item, ...change, checked: true } : item))),
      'Value corrected and checked by you.',
    );
  const select = (id: string) => {
    setSelected(id);
    setOpenId(null);
  };
  const showMeasurement = (item: Measurement) => {
    setSelected(item.biomarkerId);
    setOpenId(item.id);
    go('results');
  };

  const empty = scene === 'empty';
  return {
    route, go, scene, setScene, theme, setTheme, light, setLight, stricter, setStricter,
    biomarkers: BIOMARKERS,
    measurements: empty ? [] : measurements,
    documents: empty ? [] : documents, setDocuments,
    medications: empty ? [] : medications, setMedications,
    followUps: empty ? [] : followUps, setFollowUps,
    pinboards: empty ? [] : pinboards, setPinboards,
    favourites, setFavourites, selected, select, openId, setOpenId, showMeasurement,
    saves, save, check, correct, sheet, setSheet, toast, setToast,
  };
}

type Store = ReturnType<typeof useAppState>;
const Context = createContext<Store | null>(null);

export function StoreProvider({ children }: { children: ReactNode }) {
  return <Context.Provider value={useAppState()}>{children}</Context.Provider>;
}

export function useStore(): Store {
  const store = useContext(Context);
  if (!store) throw new Error('useStore needs StoreProvider');
  return store;
}

/** Name lookup used by every list. */
export function useNames() {
  const { biomarkers } = useStore();
  return useMemo(() => {
    const byId = new Map(biomarkers.map((item) => [item.id, item]));
    return (id: string) => byId.get(id)?.name ?? '';
  }, [biomarkers]);
}
