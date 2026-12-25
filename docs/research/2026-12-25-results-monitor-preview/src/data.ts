import type { Biomarker, Doc, FollowUp, Measurement, Medication, Pinboard } from './types';

/** Made-up data for the preview. The page says so where the reader can see it. */
export const BIOMARKERS: Biomarker[] = [
  { id: 'glucose', group: 'CMP', name: 'Blood sugar', reportName: 'Glucose', dialLabel: 'Blood sugar', about: 'This test measures the amount of sugar in your blood at the time of the test.' },
  { id: 'hemoglobin', group: 'CBC', name: 'Hemoglobin', dialLabel: 'Hemoglobin', about: 'This test measures the amount of hemoglobin, the oxygen-carrying protein in red blood cells.' },
  { id: 'wbc', group: 'CBC', name: 'White blood cells', reportName: 'WBC Count', dialLabel: 'White blood cells', about: 'This test measures the number of white blood cells in your blood.' },
  { id: 'hdl', group: 'Lipids', name: 'HDL cholesterol', reportName: 'HDLC', dialLabel: 'HDL cholesterol', about: "This test measures high-density lipoprotein cholesterol, often called 'good' cholesterol." },
  { id: 'thyroid', group: 'Thyroid', name: 'Thyroid', reportName: 'TSH', dialLabel: 'Thyroid', about: 'This test measures the level of TSH, a hormone that controls thyroid function.' },
  { id: 'rbc', group: 'CBC', name: 'Red blood cells', reportName: 'RBC Count', dialLabel: 'Red blood cells', about: 'This test measures the number of red blood cells in your blood.' },
  { id: 'platelets', group: 'CBC', name: 'Platelets', reportName: 'Platelet Count', dialLabel: 'Platelets', about: 'This test measures the number of platelets in your blood.', hiddenUnits: 1 },
  { id: 'potassium', group: 'CMP', name: 'Potassium', dialLabel: 'Potassium' },
  { id: 'creatinine', group: 'CMP', name: 'Creatinine', dialLabel: 'Creatinine', about: 'This test measures the level of creatinine, a waste product from muscle metabolism, in your blood.' },
  { id: 'alt', group: 'CMP', name: 'ALT', reportName: 'Alanine Aminotransferase', dialLabel: 'ALT', about: 'This test measures the level of ALT enzyme in your blood.' },
  { id: 'cholesterol', group: 'Lipids', name: 'Total cholesterol', dialLabel: 'Total cholesterol', about: 'This test measures the total amount of cholesterol in your blood.' },
  { id: 'ldl', group: 'Lipids', name: 'LDL cholesterol', reportName: 'LDLC', dialLabel: 'LDL cholesterol', about: "This test measures low-density lipoprotein cholesterol, often called 'bad' cholesterol." },
  { id: 'triglycerides', group: 'Lipids', name: 'Triglycerides', dialLabel: 'Triglycerides', about: 'This test measures the level of triglycerides (a type of fat) in your blood.' },
];
export const FIRST_FAVOURITES = ['glucose', 'hemoglobin', 'wbc', 'hdl', 'thyroid'];

const april = { date: '2026-04-10', document: 'April lab report', readingClarity: 'High' as const };
const january = { date: '2026-01-10', document: 'January lab report', readingClarity: 'High' as const, checked: true };
const glucose = { biomarkerId: 'glucose', unit: 'mg/dL', low: 70, high: 99 };

export const MEASUREMENTS: Measurement[] = [
  { ...glucose, ...april, id: 'g4', value: 101, checked: true, printedFlag: 'H', page: 1 },
  { ...glucose, id: 'g3', date: '2026-03-10', value: 118, checked: true, printedFlag: 'H', printedAs: '6.5 mmol/L', document: 'March lab report', page: 1, readingClarity: 'Low' },
  { ...glucose, id: 'g2', date: '2026-02-10', value: 104, checked: false, document: 'February lab report', page: 2, readingClarity: 'Medium' },
  { ...glucose, ...january, id: 'g1', value: 92, page: 1 },
  { ...april, id: 'h2', biomarkerId: 'hemoglobin', value: 14.2, unit: 'g/dL', low: 12, high: 15.5, checked: true, page: 2 },
  { ...january, id: 'h1', biomarkerId: 'hemoglobin', value: 13.9, unit: 'g/dL', low: 12, high: 15.5, page: 2 },
  { ...april, id: 'w2', biomarkerId: 'wbc', value: 7.3, unit: 'K/uL', low: 4.5, high: 11, checked: false, page: 2 },
  { ...january, id: 'w1', biomarkerId: 'wbc', value: 6.8, unit: 'K/uL', low: 4.5, high: 11, page: 2 },
  { id: 'w0', biomarkerId: 'wbc', value: 6.2, unit: 'K/uL', low: 4.5, high: 11, checked: true, document: 'Undated lab page', page: 1, readingClarity: 'Medium' },
  { ...april, id: 'l2', biomarkerId: 'hdl', value: 51, unit: 'mg/dL', low: 40, checked: false, page: 3 },
  { ...january, id: 'l1', biomarkerId: 'hdl', value: 47, unit: 'mg/dL', low: 40, page: 3 },
  { ...april, id: 'r1', biomarkerId: 'rbc', value: 4.7, unit: 'M/uL', low: 3.9, high: 5.2, checked: true, page: 2 },
  { ...april, id: 'p1', biomarkerId: 'platelets', value: 248, unit: 'K/uL', low: 150, high: 400, checked: true, page: 2 },
  { ...april, id: 'k2', biomarkerId: 'potassium', value: 4.8, unit: 'mmol/L', low: 3.5, high: 5.1, checked: true, printedFlag: 'H', page: 1 },
  { ...january, id: 'k1', biomarkerId: 'potassium', value: 4.3, unit: 'mmol/L', low: 3.5, high: 5.1, page: 1 },
  { ...april, id: 'c2', biomarkerId: 'creatinine', value: 0.9, unit: 'mg/dL', low: 0.5, high: 1.1, checked: true, page: 1 },
  { ...january, id: 'c1', biomarkerId: 'creatinine', value: 0.8, unit: 'mg/dL', low: 0.6, high: 1.3, page: 1 },
  { ...april, id: 'a1', biomarkerId: 'alt', value: 22, unit: 'U/L', high: 40, checked: true, page: 1 },
  { ...april, id: 't2', biomarkerId: 'cholesterol', value: 192, unit: 'mg/dL', high: 200, checked: true, page: 3 },
  { ...january, id: 't1', biomarkerId: 'cholesterol', value: 204, unit: 'mg/dL', high: 200, page: 3 },
  { ...april, id: 'd1', biomarkerId: 'ldl', value: 118, unit: 'mg/dL', high: 130, checked: true, page: 3 },
  { ...april, id: 'y1', biomarkerId: 'triglycerides', value: 115, unit: 'mg/dL', high: 150, checked: true, page: 3 },
];

export const DOCUMENTS: Doc[] = [
  { id: 'd4', name: 'April lab report', category: 'Lab report', date: '2026-04-10', status: 'ready' },
  { id: 'd5', name: 'April visit note', category: 'Visit note', date: '2026-04-14', status: 'ready' },
  { id: 'd3', name: 'March lab report', category: 'Lab report', date: '2026-03-10', status: 'ready' },
  { id: 'd6', name: 'Photo of clinic letter', category: 'Visit note', date: '2026-02-20', status: 'scan' },
  { id: 'd7', name: 'Chest X-ray report', category: 'Imaging', date: '2026-02-12', status: 'failed' },
  { id: 'd2', name: 'February lab report', category: 'Lab report', date: '2026-02-10', status: 'ready' },
  { id: 'd1', name: 'January lab report', category: 'Lab report', date: '2026-01-10', status: 'ready' },
];

export const MEDICATIONS: Medication[] = [
  { id: 'm1', name: 'Metformin', amount: '500', unit: 'mg tablet', frequency: 'Twice daily', instructions: 'With food', times: ['08:00', '20:00'], next: 'Today, 20:00', started: '2026-02-01', reminders: true, doses: [
    { id: 's1', when: 'Today, 08:02', kind: 'taken' }, { id: 's2', when: 'Yesterday, 20:10', kind: 'taken' }, { id: 's3', when: 'Yesterday, 08:00', kind: 'skipped', reason: 'Forgot' }] },
  { id: 'm2', name: 'Metoprolol', amount: '50', unit: 'mg tablet', frequency: 'Twice daily', times: ['08:00', '20:00'], next: 'Today, 20:00', started: '2026-01-15', reminders: true, doses: [{ id: 's4', when: 'Today, 08:03', kind: 'taken' }] },
  { id: 'm3', name: 'Methotrexate', amount: '2.5', unit: 'mg tablet', frequency: 'Weekly', times: ['09:00'], next: 'Monday, 09:00', started: '2026-03-02', reminders: false, doses: [] },
];

export const FOLLOW_UPS: FollowUp[] = [
  { id: 'f1', title: 'Repeat blood test', quote: 'Repeat fasting labs in 3 months.', document: 'April visit note', due: '2026-07-14', state: 'suggested' },
  { id: 'f2', title: 'Eye exam', quote: 'Patient to arrange a routine eye exam.', document: 'April visit note', state: 'suggested' },
  { id: 'f3', title: 'Bring medicine list', quote: 'Please bring your current medicine list to the next visit.', document: 'April visit note', due: '2026-07-14', state: 'open' },
];

export const PINBOARDS: Pinboard[] = [{ id: 'b1', name: 'July appointment', items: ['Blood sugar, 101 mg/dL, Apr 10, 2026', 'April visit note'] }];
