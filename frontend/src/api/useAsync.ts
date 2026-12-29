import { useCallback, useEffect, useState } from "react";

/** Loads data when `deps` change; ignores responses that arrive out of date. */
export function useAsync<T>(load: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    setData(null);
  }, deps);

  useEffect(() => {
    let current = true;
    setError(null);
    load()
      .then((result) => current && setData(result))
      .catch((reason: Error) => current && setError(reason.message));
    return () => {
      current = false;
    };
  }, [...deps, version]);

  return { data, error, reload };
}
