import { useCallback, useEffect, useLayoutEffect, useMemo, useRef } from 'react';

/**
 * A one-shot timer that cleans up after itself. `schedule()` starts it (a pending one is restarted), `cancel()` stops
 * it, and unmount clears it, so the callback never runs on a component that is gone. The callback and the delay are
 * read when the timer is scheduled and when it fires, so a new closure each render does not change `schedule`.
 * The returned pair keeps its identity across renders, so it is safe in effect dependency lists.
 */
export function useTimeout(callback: () => void, ms: number): { schedule: () => void; cancel: () => void } {
  const callbackRef = useRef(callback);
  const msRef = useRef(ms);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Layout effect, so a schedule() called from a child's layout effect already sees this render's callback and delay.
  useLayoutEffect(() => {
    callbackRef.current = callback;
    msRef.current = ms;
  });

  const cancel = useCallback(() => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const schedule = useCallback(() => {
    cancel();
    timerRef.current = setTimeout(() => {
      timerRef.current = null;
      callbackRef.current();
    }, msRef.current);
  }, [cancel]);

  useEffect(() => cancel, [cancel]);

  return useMemo(() => ({ schedule, cancel }), [schedule, cancel]);
}
