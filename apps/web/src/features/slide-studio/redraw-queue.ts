/** Hàng đợi vẽ lại hình: chờ ngừng gõ, mỗi lúc một lượt, luôn vẽ bản cuối. */
export interface RedrawQueue<T> {
  push: (value: T) => void;
  cancel: () => void;
  flush: () => void;
  hasPending: () => boolean;
}

export function createRedrawQueue<T>(
  draw: (value: T) => Promise<void> | void,
  delayMs: number
): RedrawQueue<T> {
  let timer: ReturnType<typeof setTimeout> | null = null;
  let running = false;
  let hasQueued = false;
  let flushRequested = false;
  let latestValue: T | undefined;

  function clearTimer() {
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
  }

  function schedule() {
    clearTimer();
    if (!hasQueued || running) return;
    if (flushRequested) {
      startNext();
      return;
    }
    timer = setTimeout(() => {
      timer = null;
      startNext();
    }, delayMs);
  }

  function startNext() {
    if (running || !hasQueued) return;
    const value = latestValue as T;
    hasQueued = false;
    flushRequested = false;
    running = true;

    let result: Promise<void> | void;
    try {
      result = draw(value);
    } catch {
      running = false;
      if (hasQueued) schedule();
      return;
    }

    Promise.resolve(result)
      .catch(() => undefined)
      .finally(() => {
        running = false;
        if (hasQueued) {
          schedule();
        }
      });
  }

  return {
    push(value: T) {
      latestValue = value;
      hasQueued = true;
      flushRequested = false;
      schedule();
    },
    cancel() {
      clearTimer();
      hasQueued = false;
      flushRequested = false;
    },
    flush() {
      if (!hasQueued) return;
      flushRequested = true;
      clearTimer();
      if (!running) {
        startNext();
      }
    },
    hasPending() {
      return hasQueued;
    },
  };
}
