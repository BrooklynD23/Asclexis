/**
 * AGU-FE-TIMER-HOOKS: the three hooks that replace raw setTimeout in components.
 *
 *   HC-TMH-001..009  useTimeout     fires once at ms, restarts on schedule, cancel, stable pair, latest callback, unmount,
 *                                   StrictMode, zero delay, schedule from a layout effect
 *   HC-TMH-030       useTimeout     schedule after unmount never runs the callback
 *   HC-TMH-031       useFlag        raise after unmount never resets the flag
 *   HC-TMH-032..035  both           under StrictMode, a call from a layout effect or a child's mount effect still works
 *   HC-TMH-010..017  useIdlePrewarm requestIdleCallback when present (timeout 2000), setTimeout 300 when absent, once, unmount,
 *                                   StrictMode
 *   HC-TMH-020..026  useFlag        raise sets, resets after ms, repeated raise restarts, stable raise, unmount, StrictMode,
 *                                   raise from a layout effect
 */
import { act, cleanup, render, renderHook } from '@testing-library/react';
import { StrictMode, useEffect, useLayoutEffect } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useFlag } from '@/hooks/useFlag';
import { useIdlePrewarm } from '@/hooks/useIdlePrewarm';
import { useTimeout } from '@/hooks/useTimeout';

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  // Unmount first: the hooks cancel through the globals the tests stub.
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('useTimeout', () => {
  it('HC-TMH-001 fires once, at ms and not before', () => {
    const callback = vi.fn();
    const { result } = renderHook(() => useTimeout(callback, 500));
    act(() => result.current.schedule());
    act(() => {
      vi.advanceTimersByTime(499);
    });
    expect(callback).not.toHaveBeenCalled();
    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(callback).toHaveBeenCalledTimes(1);
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(callback).toHaveBeenCalledTimes(1);
  });

  it('HC-TMH-002 schedule restarts a pending timer', () => {
    const callback = vi.fn();
    const { result } = renderHook(() => useTimeout(callback, 500));
    act(() => result.current.schedule());
    act(() => {
      vi.advanceTimersByTime(400);
    });
    act(() => result.current.schedule());
    act(() => {
      vi.advanceTimersByTime(400);
    });
    expect(callback).not.toHaveBeenCalled();
    act(() => {
      vi.advanceTimersByTime(100);
    });
    expect(callback).toHaveBeenCalledTimes(1);
  });

  it('HC-TMH-003 cancel stops a pending timer', () => {
    const callback = vi.fn();
    const { result } = renderHook(() => useTimeout(callback, 500));
    act(() => result.current.schedule());
    act(() => result.current.cancel());
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(callback).not.toHaveBeenCalled();
  });

  it('HC-TMH-004 does not fire after unmount', () => {
    const callback = vi.fn();
    const { result, unmount } = renderHook(() => useTimeout(callback, 500));
    act(() => result.current.schedule());
    unmount();
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(callback).not.toHaveBeenCalled();
    expect(vi.getTimerCount()).toBe(0);
  });

  it('HC-TMH-005 schedule and cancel keep their identity, and the latest callback runs', () => {
    const first = vi.fn();
    const second = vi.fn();
    const { result, rerender } = renderHook(({ cb }) => useTimeout(cb, 500), { initialProps: { cb: first } });
    const before = result.current;
    act(() => result.current.schedule());
    rerender({ cb: second });
    expect(result.current).toBe(before);
    expect(result.current.schedule).toBe(before.schedule);
    expect(result.current.cancel).toBe(before.cancel);
    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(first).not.toHaveBeenCalled();
    expect(second).toHaveBeenCalledTimes(1);
  });

  it('HC-TMH-006 the delay in force at schedule time is used', () => {
    const callback = vi.fn();
    const { result, rerender } = renderHook(({ ms }) => useTimeout(callback, ms), { initialProps: { ms: 500 } });
    rerender({ ms: 100 });
    act(() => result.current.schedule());
    act(() => {
      vi.advanceTimersByTime(100);
    });
    expect(callback).toHaveBeenCalledTimes(1);
  });

  it('HC-TMH-007 under StrictMode no timer is left after unmount', () => {
    const callback = vi.fn();
    const { result, unmount } = renderHook(() => useTimeout(callback, 500), { wrapper: StrictMode });
    act(() => result.current.schedule());
    expect(vi.getTimerCount()).toBe(1);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(callback).not.toHaveBeenCalled();
  });

  it('HC-TMH-008 a zero delay fires right after a rerender and runs the latest callback', () => {
    const first = vi.fn();
    const second = vi.fn();
    const { result, rerender } = renderHook(({ cb }) => useTimeout(cb, 0), { initialProps: { cb: first } });
    rerender({ cb: second });
    act(() => result.current.schedule());
    act(() => {
      vi.advanceTimersByTime(0);
    });
    expect(first).not.toHaveBeenCalled();
    expect(second).toHaveBeenCalledTimes(1);
  });

  it('HC-TMH-009 schedule called from a layout effect uses the ms of the same render', () => {
    const callback = vi.fn();
    const { rerender } = renderHook(
      ({ ms, tick }) => {
        const { schedule } = useTimeout(callback, ms);
        useLayoutEffect(() => {
          if (tick > 0) schedule();
        }, [tick, schedule]);
      },
      { initialProps: { ms: 500, tick: 0 } },
    );
    rerender({ ms: 0, tick: 1 });
    act(() => {
      vi.advanceTimersByTime(0);
    });
    expect(callback).toHaveBeenCalledTimes(1);
  });
});

describe('after unmount', () => {
  it('HC-TMH-030 useTimeout: a schedule after unmount never runs the callback', () => {
    const callback = vi.fn();
    const { result, unmount } = renderHook(() => useTimeout(callback, 500));
    unmount();
    act(() => result.current.schedule());
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(callback).not.toHaveBeenCalled();
  });

  it('HC-TMH-031 useFlag: a raise after unmount never resets the flag', () => {
    const { result, unmount } = renderHook(() => useFlag(2000));
    unmount();
    const errors = vi.spyOn(console, 'error').mockImplementation(() => {});
    act(() => result.current[1]());
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(errors).not.toHaveBeenCalled();
    expect(result.current[0]).toBe(false);
    errors.mockRestore();
  });
});

describe('StrictMode re-mount', () => {
  it('HC-TMH-032 useTimeout: schedule from a layout effect fires the callback', () => {
    const callback = vi.fn();
    renderHook(
      () => {
        const { schedule } = useTimeout(callback, 500);
        useLayoutEffect(() => {
          schedule();
        }, [schedule]);
      },
      { wrapper: StrictMode },
    );
    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(callback).toHaveBeenCalledTimes(1);
  });

  it('HC-TMH-033 useTimeout: schedule from a child mount effect fires the callback', () => {
    const callback = vi.fn();
    function Child({ schedule }: { schedule: () => void }) {
      useEffect(() => {
        schedule();
      }, [schedule]);
      return null;
    }
    function Parent() {
      const { schedule } = useTimeout(callback, 500);
      return <Child schedule={schedule} />;
    }
    render(
      <StrictMode>
        <Parent />
      </StrictMode>,
    );
    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(callback).toHaveBeenCalledTimes(1);
  });

  it('HC-TMH-034 useFlag: raise from a layout effect sets the flag and it resets', () => {
    const { result } = renderHook(
      () => {
        const [flag, raise] = useFlag(2000);
        useLayoutEffect(() => {
          raise();
        }, [raise]);
        return flag;
      },
      { wrapper: StrictMode },
    );
    expect(result.current).toBe(true);
    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(result.current).toBe(false);
  });

  it('HC-TMH-035 useFlag: raise from a child mount effect sets the flag and it resets', () => {
    let observed = false;
    function Child({ raise }: { raise: () => void }) {
      useEffect(() => {
        raise();
      }, [raise]);
      return null;
    }
    function Parent() {
      const [flag, raise] = useFlag(2000);
      observed = flag;
      return <Child raise={raise} />;
    }
    render(
      <StrictMode>
        <Parent />
      </StrictMode>,
    );
    expect(observed).toBe(true);
    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(observed).toBe(false);
  });
});

describe('useIdlePrewarm', () => {
  it('HC-TMH-010 uses requestIdleCallback with a 2000 ms timeout when present', () => {
    const request = vi.fn((...args: [() => void, IdleRequestOptions?]) => {
      args[0]();
      return 7;
    });
    vi.stubGlobal('requestIdleCallback', request);
    vi.stubGlobal('cancelIdleCallback', vi.fn());
    const fn = vi.fn();
    renderHook(() => useIdlePrewarm(fn));
    expect(request).toHaveBeenCalledTimes(1);
    expect(request.mock.calls[0]?.[1]).toEqual({ timeout: 2000 });
    expect(fn).toHaveBeenCalledTimes(1);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('HC-TMH-011 falls back to setTimeout 300 when requestIdleCallback is absent', () => {
    vi.stubGlobal('requestIdleCallback', undefined);
    const fn = vi.fn();
    renderHook(() => useIdlePrewarm(fn));
    act(() => {
      vi.advanceTimersByTime(299);
    });
    expect(fn).not.toHaveBeenCalled();
    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(fn).toHaveBeenCalledTimes(1);
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(fn).toHaveBeenCalledTimes(1);
  });

  it('HC-TMH-012 runs once per mount, not on re-render, and only the first fn runs', () => {
    vi.stubGlobal('requestIdleCallback', undefined);
    const setTimeoutSpy = vi.spyOn(window, 'setTimeout');
    const first = vi.fn();
    const second = vi.fn();
    const { rerender } = renderHook(({ cb }) => useIdlePrewarm(cb), { initialProps: { cb: first } });
    rerender({ cb: second });
    rerender({ cb: first });
    expect(setTimeoutSpy).toHaveBeenCalledTimes(1);
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(first).toHaveBeenCalledTimes(1);
    expect(second).not.toHaveBeenCalled();
  });

  it('HC-TMH-016 asks requestIdleCallback exactly once across re-renders', () => {
    const request = vi.fn((...args: [() => void, IdleRequestOptions?]) => args.length);
    vi.stubGlobal('requestIdleCallback', request);
    vi.stubGlobal('cancelIdleCallback', vi.fn());
    const { rerender } = renderHook(({ cb }) => useIdlePrewarm(cb), { initialProps: { cb: vi.fn() } });
    rerender({ cb: vi.fn() });
    rerender({ cb: vi.fn() });
    expect(request).toHaveBeenCalledTimes(1);
  });

  it('HC-TMH-017 under StrictMode the idle fn still runs once', () => {
    vi.stubGlobal('requestIdleCallback', undefined);
    const fn = vi.fn();
    renderHook(() => useIdlePrewarm(fn), { wrapper: StrictMode });
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(fn).toHaveBeenCalledTimes(1);
  });

  it('HC-TMH-013 unmount cancels the idle callback', () => {
    const request = vi.fn(() => 42);
    const cancel = vi.fn();
    vi.stubGlobal('requestIdleCallback', request);
    vi.stubGlobal('cancelIdleCallback', cancel);
    const fn = vi.fn();
    const { unmount } = renderHook(() => useIdlePrewarm(fn));
    unmount();
    expect(cancel).toHaveBeenCalledWith(42);
    expect(fn).not.toHaveBeenCalled();
  });

  it('HC-TMH-014 unmount clears the fallback timer', () => {
    vi.stubGlobal('requestIdleCallback', undefined);
    const fn = vi.fn();
    const { unmount } = renderHook(() => useIdlePrewarm(fn));
    unmount();
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(fn).not.toHaveBeenCalled();
    expect(vi.getTimerCount()).toBe(0);
  });

  it('HC-TMH-015 options override the idle timeout and the fallback delay', () => {
    const request = vi.fn((...args: [() => void, IdleRequestOptions?]) => args.length);
    vi.stubGlobal('requestIdleCallback', request);
    vi.stubGlobal('cancelIdleCallback', vi.fn());
    renderHook(() => useIdlePrewarm(vi.fn(), { timeout: 200 }));
    expect(request.mock.calls[0]?.[1]).toEqual({ timeout: 200 });

    vi.stubGlobal('requestIdleCallback', undefined);
    const fn = vi.fn();
    renderHook(() => useIdlePrewarm(fn, { fallbackMs: 50 }));
    act(() => {
      vi.advanceTimersByTime(50);
    });
    expect(fn).toHaveBeenCalledTimes(1);
  });
});

describe('useFlag', () => {
  it('HC-TMH-020 starts false, raise sets true, and it resets after ms', () => {
    const { result } = renderHook(() => useFlag(2000));
    expect(result.current[0]).toBe(false);
    act(() => result.current[1]());
    expect(result.current[0]).toBe(true);
    act(() => {
      vi.advanceTimersByTime(1999);
    });
    expect(result.current[0]).toBe(true);
    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(result.current[0]).toBe(false);
  });

  it('HC-TMH-021 a repeated raise restarts the countdown', () => {
    const { result } = renderHook(() => useFlag(2000));
    act(() => result.current[1]());
    act(() => {
      vi.advanceTimersByTime(1500);
    });
    act(() => result.current[1]());
    act(() => {
      vi.advanceTimersByTime(1500);
    });
    expect(result.current[0]).toBe(true);
    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(result.current[0]).toBe(false);
  });

  it('HC-TMH-022 raise keeps its identity across renders', () => {
    const { result, rerender } = renderHook(() => useFlag(2000));
    const raise = result.current[1];
    act(() => raise());
    rerender();
    expect(result.current[1]).toBe(raise);
  });

  it('HC-TMH-023 unmount clears the timer, so nothing fires after it', () => {
    const { result, unmount } = renderHook(() => useFlag(2000));
    act(() => result.current[1]());
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it('HC-TMH-024 raise after the reset starts a fresh cycle', () => {
    const { result } = renderHook(() => useFlag(100));
    act(() => result.current[1]());
    act(() => {
      vi.advanceTimersByTime(100);
    });
    expect(result.current[0]).toBe(false);
    act(() => result.current[1]());
    expect(result.current[0]).toBe(true);
    act(() => {
      vi.advanceTimersByTime(100);
    });
    expect(result.current[0]).toBe(false);
  });

  it('HC-TMH-025 under StrictMode no timer is left after unmount', () => {
    const { result, unmount } = renderHook(() => useFlag(2000), { wrapper: StrictMode });
    act(() => result.current[1]());
    expect(vi.getTimerCount()).toBe(1);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it('HC-TMH-026 raise called from a layout effect uses the ms of the same render', () => {
    const { result, rerender } = renderHook(
      ({ ms, tick }) => {
        const [flag, raise] = useFlag(ms);
        useLayoutEffect(() => {
          if (tick > 0) raise();
        }, [tick, raise]);
        return flag;
      },
      { initialProps: { ms: 500, tick: 0 } },
    );
    rerender({ ms: 0, tick: 1 });
    act(() => {
      vi.advanceTimersByTime(0);
    });
    expect(result.current).toBe(false);
  });
});
