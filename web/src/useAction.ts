import { useCallback, useState } from "react";
import { ApiError } from "./api";

/** One request at a time, with its error. A wrong key sends you back to sign in. */
export function useAction(onRefused: (message: string) => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = useCallback(
    async (work: () => Promise<void>) => {
      setBusy(true);
      setError("");
      try {
        await work();
      } catch (problem) {
        if (problem instanceof ApiError && problem.status === 401) {
          onRefused(problem.message);
        } else {
          setError(problem instanceof Error ? problem.message : "Something went wrong");
        }
      } finally {
        setBusy(false);
      }
    },
    [onRefused],
  );

  return { busy, error, run };
}
