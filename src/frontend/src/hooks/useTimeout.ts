import { useCallback, useEffect, useLayoutEffect, useMemo, useRef } from 'react';

/**
 * A one-shot timer that cleans up after itself. `schedule()` starts it (a pending one is restarted), `cancel()` stops
 * it, and unmount clears it, so the callback never runs on a component that is gone. A `schedule()` after unmount (an
 * awaited clipboard write that resolves late) may start a timer, but it fires into nothing: the callback is skipped
 * when the component is unmounted at that moment. `schedule()` is not refused while unmounted, because StrictMode's
 * re-mount leaves a window where effects run before this hook's own effect. The callback and the delay are
 * read when the timer is scheduled and when it fires, so a new closure each render does not change `schedule`.
 * The returned pair keeps its identity across renders, so it is safe in effect dependency lists.
 */
export function useTimeout(callback: () => void, ms: number): { schedule: () => void; cancel: () => void } {
  const callbackRef = useRef(callback);
  const msRef = useRef(ms);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  // Checked when the timer fires, not in schedule(): StrictMode's re-mount runs cleanup first, then child effects.
  const mountedRef = useRef(true);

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
      if (mountedRef.current) callbackRef.current();
    }, msRef.current);
  }, [cancel]);

  useEffect(() => {
    mountedRef.current = true; // StrictMode runs cleanup then effect again on the same instance.
    return () => {
      mountedRef.current = false;
      cancel();
    };
  }, [cancel]);

  return useMemo(() => ({ schedule, cancel }), [schedule, cancel]);
}
