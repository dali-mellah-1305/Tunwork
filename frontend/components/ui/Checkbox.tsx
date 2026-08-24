import type { InputHTMLAttributes, ReactNode } from "react";
import styles from "./Checkbox.module.css";

interface CheckboxProps extends InputHTMLAttributes<HTMLInputElement> {
  id: string;
  label: ReactNode;
}

export function Checkbox({ id, label, className, ...rest }: CheckboxProps) {
  return (
    <div className={[styles.wrapper, className ?? ""].filter(Boolean).join(" ")}>
      <input id={id} type="checkbox" className={styles.input} {...rest} />
      <label htmlFor={id} className={styles.label}>
        {label}
      </label>
    </div>
  );
}
