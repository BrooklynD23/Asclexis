/**
 * Fifteen glyphs drawn for this app: square ends, 1.5 px, no rounded library look. Each one stands beside its word, or
 * carries an aria-label where it stands alone.
 */
const PATHS = {
  overview: 'M3 3h6v8H3zM11 3h6v4h-6zM11 9h6v8h-6zM3 13h6v4H3z',
  results: 'M4 17V9M10 17V3M16 17v-6',
  medications: 'M12.500 3.500a4 4 0 0 1 4 6.500l-6 6a4 4 0 0 1-6-6l6-6a4 4 0 0 1 2-.500zM7.300 7.300l5.400 5.400',
  documents: 'M5 2h7l4 4v12H5zM12 2v4h4M8 10h5M8 13h5',
  ask: 'M3 4h14v10H9l-4 3v-3H3z',
  more: 'M3 6h14M3 10h14M3 14h14',
  search: 'M9 3a6 6 0 1 0 0 12A6 6 0 0 0 9 3zM13.500 13.500 18 18',
  up: 'M10 16V4M5 9l5-5 5 5',
  down: 'M10 4v12M5 11l5 5 5-5',
  dash: 'M4 10h12',
  check: 'M4 10.500 8 14.500 16 5.500',
  open: 'M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14z',
  chevron: 'M5 8l5 5 5-5',
  info: 'M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM10 9v5M10 6v1.200',
  close: 'M5 5l10 10M15 5 5 15',
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 20 20" aria-hidden="true" focusable="false">
      <path d={PATHS[name]} />
    </svg>
  );
}
