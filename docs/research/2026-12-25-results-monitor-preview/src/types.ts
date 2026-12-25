export type BiomarkerId = 'glucose' | 'hemoglobin' | 'wbc' | 'lipids' | 'thyroid';

export interface Biomarker {
  id: BiomarkerId;
  /** The everyday name, used in headings. */
  name: string;
  /** What the lab prints, when it differs. Always shown too, so a reader can match it to the paper. */
  reportName?: string;
  /** Shown on the dial. */
  dialLabel: string;
  /** First sentence of the app's own text for this test (modules/test_intent.py). Not written for this design. */
  about: string;
}

/** Every field here exists on the app's Observation record or its document. Fasting status and doctor notes do not. */
export interface Measurement {
  id: string;
  biomarkerId: BiomarkerId;
  date: string;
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
export type LoadState = 'ready' | 'loading' | 'error';
export type SaveState = 'idle' | 'saving' | 'failed';

export interface Medication {
  id: string;
  name: string;
  dose: string;
  schedule: string;
  next: string;
}
