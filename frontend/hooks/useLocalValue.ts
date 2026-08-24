"use client";

import { useEffect, useState } from "react";

/**
 * Tampon local pour un champ de formulaire : la frappe met a jour l'etat
 * local (pas de rerender du reste de l'editeur / de la preview a chaque
 * caractere), et `commit` ne propage vers le CV partage qu'au blur. Se
 * resynchronise si la valeur amont change en dehors de ce champ (ex :
 * suggestion IA appliquee, chargement initial).
 */
export function useLocalValue<T>(value: T, onCommit: (value: T) => void) {
  const [local, setLocal] = useState(value);

  useEffect(() => {
    setLocal(value);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  function commit() {
    if (local !== value) {
      onCommit(local);
    }
  }

  return { local, setLocal, commit };
}
