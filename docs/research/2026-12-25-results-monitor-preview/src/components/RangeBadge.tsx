import { PLACE_WORDS } from '../lab';
import type { RangePlace } from '../types';
import { Icon } from './Icon';

const ICON = { above: 'up', below: 'down', within: 'dash', none: 'dash' } as const;

/** Icon plus words. Colour only repeats what the words already say. */
export function RangeBadge({ place }: { place: RangePlace }) {
  return (
    <span className={`badge badge-${place}`}>
      <Icon name={ICON[place]} size={13} />
      {PLACE_WORDS[place]}
    </span>
  );
}
