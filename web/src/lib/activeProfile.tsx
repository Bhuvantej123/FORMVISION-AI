import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

import type { ProfileOut } from "@/api/types";

const STORAGE_KEY = "formvision.profile";

function readStored(): number | null {
  try {
    const value = Number(localStorage.getItem(STORAGE_KEY));
    return Number.isInteger(value) && value > 0 ? value : null;
  } catch {
    return null;
  }
}

interface ActiveProfile {
  id: number | null;
  setId: (id: number | null) => void;
}

const ActiveContext = createContext<ActiveProfile>({ id: null, setId: () => undefined });

export function ActiveProfileProvider({ children }: { children: ReactNode }) {
  const [id, setState] = useState<number | null>(readStored);
  const setId = useCallback((next: number | null) => {
    setState(next);
    try {
      if (next == null) localStorage.removeItem(STORAGE_KEY);
      else localStorage.setItem(STORAGE_KEY, String(next));
    } catch {
      // The choice still applies for this visit.
    }
  }, []);
  const value = useMemo(() => ({ id, setId }), [id, setId]);
  return <ActiveContext.Provider value={value}>{children}</ActiveContext.Provider>;
}

export const useActiveProfile = () => useContext(ActiveContext);

const MeContext = createContext<ProfileOut | null>(null);

export const MeProvider = MeContext.Provider;

/** The signed-in person. Only used inside screens behind RequireProfile. */
export function useMe(): ProfileOut {
  const me = useContext(MeContext);
  if (!me) throw new Error("useMe needs a profile");
  return me;
}
