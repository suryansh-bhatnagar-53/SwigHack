// The backend takes ~10 s to start. A page opened before it is up gets "Can't reach the server" (or a
// 5xx from Vite's proxy) for the calls it makes on load, and showed no demo-login buttons, no campus
// and "Log in" for a saved login. So those calls ask again every 2 s, for up to 30 s.
// A real answer from the backend, even an error such as 401 (token no longer valid), is never retried.
export const RETRY_EVERY_MS = 2000;
export const RETRY_TIMES = 15; // 15 x 2 s = 30 s

/** True when the backend isn't up yet: no answer at all, or a server error (Vite's proxy answers 502). */
export function backendNotUp(error) {
  return !error?.status || error.status >= 500;
}

/**
 * Runs request() (a function that returns a promise, e.g. () => apiGet("/api/campus")) and, while the
 * backend isn't up yet, runs it again every 2 s, up to 15 times. Then onDone(data) or onFail(error).
 * Returns stop(): call it when the page goes away (useEffect cleanup), so nothing runs after that.
 */
export function askWhileStarting(request, onDone, onFail = () => {}) {
  let stopped = false;
  let timer = null;
  let triesLeft = RETRY_TIMES;
  function ask() {
    request().then(
      (data) => !stopped && onDone(data),
      (error) => {
        if (stopped) return;
        if (triesLeft > 0 && backendNotUp(error)) {
          triesLeft -= 1;
          timer = setTimeout(ask, RETRY_EVERY_MS);
        } else {
          onFail(error);
        }
      },
    );
  }
  ask();
  return () => {
    stopped = true;
    clearTimeout(timer);
  };
}
