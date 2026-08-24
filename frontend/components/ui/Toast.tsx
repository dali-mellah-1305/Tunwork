import type { ReactNode } from "react";
import styles from "./Toast.module.css";

type ToastVariant = "error" | "success" | "info";

interface ToastProps {
  variant?: ToastVariant;
  children: ReactNode;
  onDismiss: () => void;
}

export function Toast({ variant = "info", children, onDismiss }: ToastProps) {
  return (
    <div
      className={[styles.toast, styles[variant]].join(" ")}
      role={variant === "error" ? "alert" : "status"}
      aria-live={variant === "error" ? "assertive" : "polite"}
    >
      <span aria-hidden="true" className={styles.icon}>
        {variant === "error" ? "⚠" : variant === "success" ? "✓" : "ℹ"}
      </span>
      <span className={styles.message}>{children}</span>
      <button type="button" className={styles.dismiss} onClick={onDismiss} aria-label="Fermer la notification">
        ✕
      </button>
    </div>
  );
}
