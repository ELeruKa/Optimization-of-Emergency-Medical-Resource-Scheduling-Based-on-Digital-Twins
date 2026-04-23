import { useEffect, useRef } from 'react';

export default function useLoopSocket(enabled, intervalMs, callback, onCycleTiming) {
  const timerRef = useRef(null);

  useEffect(() => {
    const clearTimer = () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
    };

    if (!enabled) {
      clearTimer();
      return undefined;
    }

    let cancelled = false;
    const waitMs = Math.max(0, Number(intervalMs) || 0);

    const sleep = (ms) =>
      new Promise((resolve) => {
        timerRef.current = setTimeout(resolve, Math.max(0, ms));
      });

    const runSerialLoop = async () => {
      let seq = 0;
      while (!cancelled) {
        const startedAt = Date.now();
        let result = null;
        try {
          result = await Promise.resolve(callback({ trigger: 'auto', sequence: seq }));
        } catch (err) {
          console.error('auto loop callback failed', err);
        }
        const endedAt = Date.now();
        const computeMs = Math.max(0, endedAt - startedAt);
        const waitAfterMs = Math.max(0, waitMs - computeMs);
        const totalMs = computeMs + waitAfterMs;

        if (typeof onCycleTiming === 'function') {
          onCycleTiming({
            sequence: seq,
            startedAt,
            endedAt,
            computeMs,
            waitMs: waitAfterMs,
            totalMs,
            result,
          });
        }

        if (cancelled) {
          break;
        }
        await sleep(waitAfterMs);
        seq += 1;
      }
    };

    runSerialLoop();

    return () => {
      cancelled = true;
      clearTimer();
    };
  }, [enabled, intervalMs, callback, onCycleTiming]);
}
