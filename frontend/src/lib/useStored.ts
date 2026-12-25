import { useCallback, useEffect, useState } from "react";

/** Like useState, but the browser remembers the value after the page closes. */
export function useStored<T>(key: string, initial: T): [T, (value: T) => void] {
  // Pages are built ahead of time, so the saved value is only known after the first draw.
  const [value, setValue] = useState(initial);
  useEffect(() => {
    try {
      const text = window.localStorage.getItem(key);
      if (text !== null) setValue(JSON.parse(text));
    } catch {
      // Private windows can block storage. The site still works without it.
    }
  }, [key]);
  const save = useCallback(
    (next: T) => {
      setValue(next);
      try {
        window.localStorage.setItem(key, JSON.stringify(next));
      } catch {
        // As above.
      }
    },
    [key],
  );
  return [value, save];
}
