import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';

/**
 * A boolean that is false until `raise()` is called, then true for `ms`, then false again (the "Copied" label). A second
 * `raise()` restarts the countdown, and unmount clears it. A `raise()` after unmount may start a timer, but the reset
 * is skipped when the component is unmounted at that moment. It is not refused while unmounted, because StrictMode's
 * re-mount leaves a window where effects run before this hook's own effect. `raise` keeps its identity across renders.
 */
export function useFlag(ms: number): [boolean, () => void] {
  const [flag, setFlag] = useState(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const msRef = useRef(ms);
  // Checked when the timer fires, not in raise(): StrictMode's re-mount runs cleanup first, then child effects.
  const mountedRef = useRef(true);

  // Layout effect, so a raise() called from a layout effect already sees this render's delay.
  useLayoutEffect(() => {
    msRef.current = ms;
  });

  const raise = useCallback(() => {
    if (timerRef.current !== null) clearTimeout(timerRef.current);
    setFlag(true);
    timerRef.current = setTimeout(() => {
      timerRef.current = null;
      if (mountedRef.current) setFlag(false);
    }, msRef.current);
  }, []);

  useEffect(() => {
    mountedRef.current = true; // StrictMode runs cleanup then effect again on the same instance.
    return () => {
      mountedRef.current = false;
      if (timerRef.current !== null) clearTimeout(timerRef.current);
    };
  }, []);

  return [flag, raise];
}
