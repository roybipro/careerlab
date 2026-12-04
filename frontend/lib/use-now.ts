import { useEffect, useState } from "react";

/**
 * The current time in ms, refreshed every minute and when the tab becomes visible again,
 * so relative labels ("today", "tomorrow") stay right in a tab left open across midnight.
 */
export function useNow(intervalMs = 60_000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const tick = () => setNow(Date.now());
    const id = window.setInterval(tick, intervalMs);
    document.addEventListener("visibilitychange", tick);
    return () => {
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [intervalMs]);
  return now;
}
