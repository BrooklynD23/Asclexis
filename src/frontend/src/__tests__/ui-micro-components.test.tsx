/**
 * UI-MICRO components sweep (part 1 of 3): the shell, citation, dose, memory and card components
 * use the ui/ primitives instead of raw <button>, name their transitions, and print no "abnormal".
 * HC-UIMIC-C-001 source scan, HC-UIMIC-C-002 rendered copy, HC-UIMIC-C-003 rendered press targets.
 */
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { InterpretedResultCard } from '@/components/lab-interpreter/InterpretedResultCard';
import { MobileTabBar } from '@/components/layout/MobileTabBar';
import { IconRail } from '@/components/layout/IconRail';
import type { InterpretationResponse } from '@/services/types';

const SWEPT = [
  'layout/IconRail.tsx',
  'layout/TopBar.tsx',
  'layout/MobileTabBar.tsx',
  'layout/ProfileMenu.tsx',
  'lab-interpreter/CitationTooltip.tsx',
  'lab-interpreter/InterpretedResultCard.tsx',
  'medication-coach/DoseLoggingModal.tsx',
  'MemoryManager.tsx',
];

const read = (rel: string) => readFileSync(resolve(__dirname, '../components', rel), 'utf8');

describe('UI-MICRO components sweep', () => {
  it.each(SWEPT)('HC-UIMIC-C-001: %s has no raw <button and no unnamed or tiny style', (rel) => {
    const src = read(rel);
    expect(src).not.toMatch(/<button[\s>]/);
    expect(src).not.toMatch(/transition-all/);
    expect(src).not.toMatch(/text-\[(9|10)px\]/);
  });

  it('HC-UIMIC-C-002: an abnormal_high result prints "outside the reference range (per report)", not the raw value', () => {
    const interpretation: InterpretationResponse = {
      id: 'interp-1',
      observation_id: 'obs-1',
      interpretation_text: 'Plain text.',
      severity_level: 'abnormal_high',
      advice_text: null,
      citations: [],
      context: null,
      model_id: 'template-v1',
      model_tier: 'template',
      confidence_score: 0.9,
      requires_physician_review: false,
      physician_review_reason: null,
      viewed_at: null,
      created_at: '2026-01-01T00:00:00Z',
    };
    const { container } = render(<InterpretedResultCard interpretation={interpretation} />);
    expect(container.textContent).not.toMatch(/abnormal/i);
    expect(container.textContent).toMatch(/outside the reference range \(per report\)/i);
  });

  it.each([
    ['MobileTabBar', <MobileTabBar key="m" />],
    ['IconRail', <IconRail key="i" />],
  ])('HC-UIMIC-C-003: the %s More button is a 44 px press target', (_name, ui) => {
    const { container } = render(<MemoryRouter>{ui}</MemoryRouter>);
    const buttons = container.querySelectorAll('button');
    expect(buttons.length).toBeGreaterThan(0);
    for (const b of buttons) {
      expect(b.className).toContain('min-h-target');
      expect(b.className).toContain('min-w-target');
    }
  });
});
