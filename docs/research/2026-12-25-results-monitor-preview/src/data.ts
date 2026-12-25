import type { Biomarker, Measurement, Medication } from './types';

/** Sample data for the preview. The page says so where the reader can see it. */
export const BIOMARKERS: Biomarker[] = [
  { id: 'glucose', name: 'Blood sugar', reportName: 'Glucose', dialLabel: 'Blood sugar', about: 'This test measures the amount of sugar in your blood at the time of the test.' },
  { id: 'hemoglobin', name: 'Hemoglobin', dialLabel: 'Hemoglobin', about: 'This test measures the amount of hemoglobin, the oxygen-carrying protein in red blood cells.' },
  { id: 'wbc', name: 'White blood cells', reportName: 'WBC Count', dialLabel: 'White blood cells', about: 'This test measures the number of white blood cells in your blood.' },
  { id: 'lipids', name: 'HDL cholesterol', reportName: 'HDLC', dialLabel: 'Cholesterol', about: "This test measures high-density lipoprotein cholesterol, often called 'good' cholesterol." },
  { id: 'thyroid', name: 'Thyroid', reportName: 'TSH', dialLabel: 'Thyroid', about: 'This test measures the level of TSH, a hormone that controls thyroid function.' },
];

const april = { document: 'April lab report', readingClarity: 'High' as const };
const glucose = { biomarkerId: 'glucose' as const, unit: 'mg/dL', low: 70, high: 99 };

export const MEASUREMENTS: Measurement[] = [
  { ...glucose, ...april, id: 'g4', date: '2026-04-10', value: 101, checked: true, printedFlag: 'H', page: 1 },
  { ...glucose, id: 'g3', date: '2026-03-10', value: 118, checked: true, printedFlag: 'H', printedAs: '6.5 mmol/L', document: 'March lab report', page: 1, readingClarity: 'Low' },
  { ...glucose, id: 'g2', date: '2026-02-10', value: 104, checked: false, document: 'February lab report', page: 2, readingClarity: 'Medium' },
  { ...glucose, id: 'g1', date: '2026-01-10', value: 92, checked: true, document: 'January lab report', page: 1, readingClarity: 'High' },
  { ...april, id: 'h2', biomarkerId: 'hemoglobin', date: '2026-04-10', value: 14.2, unit: 'g/dL', low: 12, high: 15.5, checked: true, page: 2 },
  { id: 'h1', biomarkerId: 'hemoglobin', date: '2026-01-10', value: 13.9, unit: 'g/dL', low: 12, high: 15.5, checked: true, document: 'January lab report', page: 2, readingClarity: 'High' },
  { ...april, id: 'w2', biomarkerId: 'wbc', date: '2026-04-10', value: 7.3, unit: 'K/uL', low: 4.5, high: 11, checked: false, page: 2 },
  { id: 'w1', biomarkerId: 'wbc', date: '2026-01-10', value: 6.8, unit: 'K/uL', low: 4.5, high: 11, checked: true, document: 'January lab report', page: 2, readingClarity: 'High' },
  { ...april, id: 'l2', biomarkerId: 'lipids', date: '2026-04-10', value: 51, unit: 'mg/dL', low: 40, checked: false, page: 3 },
  { id: 'l1', biomarkerId: 'lipids', date: '2026-01-10', value: 47, unit: 'mg/dL', low: 40, checked: true, document: 'January lab report', page: 3, readingClarity: 'High' },
];

export const MEDICATIONS: Medication[] = [
  { id: 'm1', name: 'Metformin', dose: '500 mg tablet', schedule: 'Twice daily', next: 'Today, 20:00' },
  { id: 'm2', name: 'Metoprolol', dose: '50 mg tablet', schedule: 'Twice daily', next: 'Today, 20:00' },
  { id: 'm3', name: 'Methotrexate', dose: '2.5 mg tablet', schedule: 'Weekly', next: 'Monday, 09:00' },
];
