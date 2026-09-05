"use client";

import { useState } from "react";
import { Spinner } from "@/components/ui/Spinner";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { ApiError } from "@/types";
import styles from "./UndoRedoControls.module.css";

/**
 * Commandes Annuler / Rétablir de la barre d'action.
 *
 * Toute modification du CV passée par l'historique de versions est annulable
 * en un clic. Les deux commandes vident d'abord la file d'autosave (voir
 * `CvEditorContext.undo`) : sans cela, une saisie encore en attente
 * atterrirait après l'annulation.
 */
export function UndoRedoControls() {
  const { canUndo, canRedo, undo, redo } = useCvEditor();
  const { showToast } = useToast();
  const [pending, setPending] = useState<"undo" | "redo" | null>(null);

  async function run(action: "undo" | "redo") {
    if (pending) return;
    setPending(action);
    try {
      await (action === "undo" ? undo() : redo());
    } catch (error) {
      // 409 = plus rien à annuler/rétablir : l'état affiché était en retard
      // (autre onglet, purge). Ce n'est pas une panne, on le dit simplement.
      const message =
        error instanceof ApiError && error.status === 409
          ? error.message
          : action === "undo"
            ? "Impossible d'annuler pour le moment."
            : "Impossible de rétablir pour le moment.";
      showToast(message, "error");
    } finally {
      setPending(null);
    }
  }

  return (
    <div className={styles.group}>
      <button
        type="button"
        className={styles.button}
        onClick={() => run("undo")}
        disabled={!canUndo || pending !== null}
        title="Annuler la dernière modification"
        aria-label="Annuler la dernière modification"
      >
        {pending === "undo" ? (
          <Spinner size={13} />
        ) : (
          <span className={styles.glyph} aria-hidden="true">
            ↶
          </span>
        )}
        <span className={styles.label}>Annuler</span>
      </button>
      <button
        type="button"
        className={styles.button}
        onClick={() => run("redo")}
        disabled={!canRedo || pending !== null}
        title="Rétablir la modification annulée"
        aria-label="Rétablir la modification annulée"
      >
        {pending === "redo" ? (
          <Spinner size={13} />
        ) : (
          <span className={styles.glyph} aria-hidden="true">
            ↷
          </span>
        )}
        <span className={styles.label}>Rétablir</span>
      </button>
    </div>
  );
}
