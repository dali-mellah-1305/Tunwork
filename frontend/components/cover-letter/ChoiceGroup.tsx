import { useId } from "react";
import styles from "./CoverLetter.module.css";

interface ChoiceOption<T extends string> {
  value: T;
  label: string;
  hint?: string;
}

interface ChoiceGroupProps<T extends string> {
  legend: string;
  options: ReadonlyArray<ChoiceOption<T>>;
  value: T;
  onChange: (value: T) => void;
  disabled?: boolean;
}

/** Groupe de boutons radio natifs (clavier et lecteurs d'ecran) presentes en pastilles. */
export function ChoiceGroup<T extends string>({ legend, options, value, onChange, disabled }: ChoiceGroupProps<T>) {
  const name = useId();
  return (
    <fieldset className={styles.choiceGroup} disabled={disabled}>
      <legend className={styles.choiceLegend}>{legend}</legend>
      <div className={styles.choiceList}>
        {options.map((option) => (
          <div key={option.value} className={styles.choice}>
            <input
              className={styles.choiceInput}
              type="radio"
              name={name}
              value={option.value}
              checked={option.value === value}
              onChange={() => onChange(option.value)}
              aria-label={option.hint ? `${option.label}, ${option.hint}` : option.label}
            />
            <span className={styles.choiceLabel} aria-hidden="true">
              {option.label}
              {option.hint ? <span className={styles.choiceHint}>{option.hint}</span> : null}
            </span>
          </div>
        ))}
      </div>
    </fieldset>
  );
}
