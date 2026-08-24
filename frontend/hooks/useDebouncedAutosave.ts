"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type SaveStatus = "idle" | "saving" | "saved" | "error";

interface SaveOptions {
  keepalive?: boolean;
}

const DEFAULT_DELAY_MS = 900;

/**
 * Canal d'autosave debounce pour une "tranche" de CV (informations
 * personnelles, une section repetable, ...). Garantit une seule ecriture en
 * vol a la fois : une nouvelle valeur arrivant pendant une sauvegarde est
 * retenue et sauvegardee des que la precedente se termine, jamais en
 * parallele (cf. decision d'architecture sur les endpoints de remplacement
 * en masse).
 */
export function useDebouncedAutosave<T>(
  save: (value: T, options?: SaveOptions) => Promise<unknown>,
  delayMs: number = DEFAULT_DELAY_MS
) {
  const [status, setStatus] = useState<SaveStatus>("idle");
  const timerRef = useRef<number | null>(null);
  const pendingRef = useRef<T | null>(null);
  const savingRef = useRef(false);
  const saveRef = useRef(save);
  saveRef.current = save;

  const flush = useCallback(async (options?: SaveOptions) => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    if (pendingRef.current === null || savingRef.current) return;

    const value = pendingRef.current;
    pendingRef.current = null;
    savingRef.current = true;
    setStatus("saving");
    try {
      await saveRef.current(value, options);
      setStatus("saved");
    } catch {
      setStatus("error");
    } finally {
      savingRef.current = false;
      if (pendingRef.current !== null) {
        flush(options);
      }
    }
  }, []);

  const schedule = useCallback(
    (value: T) => {
      pendingRef.current = value;
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
      timerRef.current = window.setTimeout(() => {
        flush();
      }, delayMs);
    },
    [delayMs, flush]
  );

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
      // La page se demonte (navigation) : on tente une derniere ecriture
      // "best effort" avec keepalive pour ne pas perdre la derniere saisie.
      if (pendingRef.current !== null && !savingRef.current) {
        flush({ keepalive: true });
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return { status, schedule, flush };
}
