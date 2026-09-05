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
 *
 * `flush()` est aussi appele explicitement (bouton "Suivant" du wizard, cf.
 * `CvEditorContext.flushPending`) et doit donc refleter fidelement l'etat
 * reel de la persistance :
 * - s'il y a deja une ecriture en vol, on l'attend au lieu d'ignorer l'appel
 *   (sinon un flush declenche pile pendant le debounce naturel repondrait
 *   "sauvegarde" avant que la requete n'ait reellement abouti) ;
 * - en cas d'echec, la valeur est remise en file (au lieu d'etre perdue)
 *   pour qu'un nouvel appel a `flush` - un nouveau clic sur "Suivant" par
 *   exemple - la renvoie reellement, sans jamais la renvoyer seule en boucle
 *   serree.
 */
export function useDebouncedAutosave<T>(
  save: (value: T, options?: SaveOptions) => Promise<unknown>,
  delayMs: number = DEFAULT_DELAY_MS
) {
  const [status, setStatus] = useState<SaveStatus>("idle");
  const timerRef = useRef<number | null>(null);
  const pendingRef = useRef<T | null>(null);
  const inFlightRef = useRef<Promise<boolean> | null>(null);
  const saveRef = useRef(save);
  saveRef.current = save;

  const flush = useCallback(async (options?: SaveOptions): Promise<boolean> => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    if (inFlightRef.current) {
      await inFlightRef.current;
    }

    let ok = true;
    while (pendingRef.current !== null) {
      const value = pendingRef.current;
      pendingRef.current = null;
      setStatus("saving");
      const attempt = saveRef.current(value, options).then(
        () => true,
        () => false
      );
      inFlightRef.current = attempt;
      ok = await attempt;
      inFlightRef.current = null;
      if (ok) {
        setStatus("saved");
      } else {
        setStatus("error");
        if (pendingRef.current === null) {
          pendingRef.current = value;
        }
        break;
      }
    }
    return ok;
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
      if (pendingRef.current !== null) {
        flush({ keepalive: true });
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return { status, schedule, flush };
}
