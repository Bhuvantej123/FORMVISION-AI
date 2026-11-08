import { useSyncExternalStore } from "react";

/** Subscribe to a media query, for choices that CSS alone cannot make, such as canvas composition. */
export function useMedia(query: string): boolean {
  return useSyncExternalStore(
    (notify) => {
      const list = window.matchMedia(query);
      list.addEventListener("change", notify);
      return () => list.removeEventListener("change", notify);
    },
    () => window.matchMedia(query).matches,
  );
}

export const useIsNarrow = () => useMedia("(max-width: 760px)");
