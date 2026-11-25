import { useEffect, useState } from "react";

// The clock the elapsed times read: it ticks every second while something is waiting or running.
export function useNow(ticking: boolean) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!ticking) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [ticking]);
  return ticking ? now : Date.now();
}
