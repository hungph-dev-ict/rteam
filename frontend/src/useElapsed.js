import { useEffect, useState } from 'react';

/** Seconds since `key` last became truthy, so that waiting never looks frozen. */
export default function useElapsed(key) {
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    setSeconds(0);
    if (!key) return undefined;
    const start = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - start) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [key]);

  return seconds;
}
