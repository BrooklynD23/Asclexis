/**
 * CategoryBadge — colored badge showing document category.
 */

import { cn } from '@/utils/cn';

const CATEGORY_STYLES: Record<string, { bg: string; text: string; label: string }> = {
  imaging: { bg: 'bg-status-info-subtle', text: 'text-status-info', label: 'Imaging' },
  pathology: { bg: 'bg-accent-subtle', text: 'text-accent', label: 'Pathology' },
  visit_notes: { bg: 'bg-status-verified-subtle', text: 'text-status-verified', label: 'Visit Notes' },
  lab: { bg: 'bg-status-caution-subtle', text: 'text-status-caution', label: 'Lab' },
  unknown: { bg: 'bg-surface-muted', text: 'text-ink-tertiary', label: 'Uncategorized' },
};

interface CategoryBadgeProps {
  category: string;
  confidence?: number;
  className?: string;
}

export function CategoryBadge({ category, confidence, className }: CategoryBadgeProps) {
  const style = CATEGORY_STYLES[category] ?? CATEGORY_STYLES.unknown;

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium',
        style.bg,
        style.text,
        className
      )}
    >
      {style.label}
      {confidence !== undefined && confidence < 0.8 && (
        <span className="text-[10px] opacity-60" title={`${Math.round(confidence * 100)}% confidence`}>
          ?
        </span>
      )}
    </span>
  );
}
