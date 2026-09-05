"use client";

import styles from "./SegmentedControl.module.css";

export interface SegmentOption {
  value: string;
  label: string;
  hint?: string | null;
}

interface SegmentedControlProps {
  label?: string;
  options: SegmentOption[];
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  name: string;
}

/**
 * Choix exclusif parmi 2 à 4 options courtes. Rendu en groupe de boutons
 * radio : le candidat voit toutes les options d'un coup, contrairement à un
 * menu déroulant qui les cache derrière un clic.
 */
export function SegmentedControl({
  label,
  options,
  value,
  onChange,
  disabled = false,
  name,
}: SegmentedControlProps) {
  const selected = options.find((option) => option.value === value);

  return (
    <div className={styles.field}>
      {label ? <span className={styles.label}>{label}</span> : null}
      <div className={styles.group} role="radiogroup" aria-label={label ?? name}>
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={option.value === value}
            className={[styles.segment, option.value === value ? styles.active : ""]
              .filter(Boolean)
              .join(" ")}
            onClick={() => onChange(option.value)}
            disabled={disabled}
          >
            {option.label}
          </button>
        ))}
      </div>
      {selected?.hint ? <span className={styles.hint}>{selected.hint}</span> : null}
    </div>
  );
}
