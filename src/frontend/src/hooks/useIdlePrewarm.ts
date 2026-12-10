import { useEffect, useRef } from 'react';

interface IdlePrewarmOptions {
  /** requestIdleCallback's own deadline: it runs by then even if the page never goes idle. */
  timeout?: number;
  /** Where requestIdleCallback is missing (Safari), the delay before `fn` runs from a plain timer. */
  fallbackMs?: number;
}

/**
 * Runs `fn` once per mount while the page is idle, to pay a first-call cost (ICU date data, a font) off the click
 * path. requestIdleCallback with a 2000 ms deadline; without it, a 300 ms timer. Both are cancelled on unmount.
 * Only the first `fn` is used, and `timeout` and `fallbackMs` are read from the first render only: the effect does not
 * rerun when the closure or the options change.
 */
export function useIdlePrewarm(fn: () => void, { timeout = 2000, fallbackMs = 300 }: IdlePrewarmOptions = {}): void {
  const fnRef = useRef(fn);
  const optionsRef = useRef({ timeout, fallbackMs });

  useEffect(() => {
    const run = () => fnRef.current();
    const { timeout: idleTimeout, fallbackMs: delay } = optionsRef.current;
    if (typeof window.requestIdleCallback === 'function') {
      const handle = window.requestIdleCallback(run, { timeout: idleTimeout });
      return () => window.cancelIdleCallback(handle);
    }
    const handle = window.setTimeout(run, delay);
    return () => window.clearTimeout(handle);
  }, []);
}
