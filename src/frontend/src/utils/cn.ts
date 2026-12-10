import { type ClassValue, clsx } from 'clsx';
import { extendTailwindMerge } from 'tailwind-merge';

// min-h-target and min-w-target are custom @utility classes (styles). Without this, twMerge does not know they are
// min-height / min-width, so a later min-h-[56px] does not replace min-h-target and the larger one wins in the CSS.
const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      'min-h': [{ 'min-h': ['target'] }],
      'min-w': [{ 'min-w': ['target'] }],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
