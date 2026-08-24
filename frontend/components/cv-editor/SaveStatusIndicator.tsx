import type { SaveStatus } from "@/hooks/useDebouncedAutosave";
import styles from "./SaveStatusIndicator.module.css";

const LABELS: Record<SaveStatus, string> = {
  idle: "",
  saving: "Enregistrement…",
  saved: "Enregistré",
  error: "Erreur de sauvegarde",
};

export function SaveStatusIndicator({ status }: { status: SaveStatus }) {
  if (status === "idle") return null;

  return (
    <span
      className={[styles.indicator, styles[status]].join(" ")}
      role={status === "error" ? "alert" : "status"}
      aria-live="polite"
    >
      {status === "saving" ? <span className={styles.dot} aria-hidden="true" /> : null}
      {LABELS[status]}
    </span>
  );
}
