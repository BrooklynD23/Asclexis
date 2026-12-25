export type BiomarkerId = string;
export type Group = 'CBC' | 'CMP' | 'Lipids' | 'Thyroid';

export interface Biomarker {
  id: BiomarkerId;
  /** The everyday name, used in headings. */
  name: string;
  /** What the lab prints, when it differs. Always shown too, so a reader can match it to the paper. */
  reportName?: string;
  /** Shown on the dial. */
  dialLabel: string;
  group: Group;
  /** First sentence of the app's own text for this test (modules/test_intent.py). Absent when the app has none. */
  about?: string;
  /** Values the app could not chart because it does not know their unit. */
  hiddenUnits?: number;
}

/** Every field here exists on the app's Observation record or its document. Fasting status and doctor notes do not. */
export interface Measurement {
  id: string;
  biomarkerId: BiomarkerId;
  date?: string;
  value: number;
  unit: string;
  low?: number;
  high?: number;
  checked: boolean;
  /** The mark printed on the report itself, if there was one. */
  printedFlag?: 'H' | 'L';
  printedAs?: string;
  document: string;
  page: number;
  readingClarity: 'High' | 'Medium' | 'Low';
}

export type RangePlace = 'above' | 'below' | 'within' | 'none';
export type LightMode = 'calm' | 'glow';
export type Theme = 'dark' | 'light';
export type SaveState = 'idle' | 'saving' | 'failed';

export interface Dose {
  id: string;
  when: string;
  kind: 'taken' | 'skipped';
  reason?: string;
}

export interface Medication {
  id: string;
  name: string;
  generic?: string;
  amount: string;
  unit: string;
  frequency: string;
  instructions?: string;
  times: string[];
  next: string;
  started: string;
  reminders: boolean;
  doses: Dose[];
}

export type DocStatus = 'ready' | 'scan' | 'failed' | 'reading';

export interface Doc {
  id: string;
  name: string;
  category: 'Lab report' | 'Visit note' | 'Imaging';
  date: string;
  status: DocStatus;
}

export interface FollowUp {
  id: string;
  title: string;
  quote: string;
  document: string;
  due?: string;
  state: 'suggested' | 'open' | 'done' | 'ignored';
}

export interface Pinboard {
  id: string;
  name: string;
  items: string[];
}
