"use client";

import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { DatePrecision } from "@/types/cv";
import styles from "./DatePrecisionField.module.css";

interface DatePrecisionFieldProps {
  id: string;
  label: string;
  value?: string | null;
  precision?: DatePrecision | null;
  hint?: string;
  error?: string;
  onChange: (value: string | null, precision: DatePrecision | null) => void;
}

function inputValue(value: string | null | undefined, precision: DatePrecision): string {
  if (!value) return "";
  if (precision === "year") return value.slice(0, 4);
  if (precision === "month") return value.slice(0, 7);
  return value.slice(0, 10);
}

function technicalValue(value: string, precision: DatePrecision): string | null {
  if (!value) return null;
  if (precision === "year") return /^\d{4}$/.test(value) ? `${value}-01-01` : null;
  if (precision === "month") return /^\d{4}-\d{2}$/.test(value) ? `${value}-01` : null;
  return /^\d{4}-\d{2}-\d{2}$/.test(value) ? value : null;
}

/**
 * Champ date conscient de sa precision. Une date importee "2022-05" est
 * stockee techniquement comme 2022-05-01 mais l'interface n'affiche que
 * mai 2022, jamais le jour artificiel.
 */
export function DatePrecisionField({
  id,
  label,
  value,
  precision,
  hint,
  error,
  onChange,
}: DatePrecisionFieldProps) {
  const currentPrecision = precision ?? "day";

  function handlePrecisionChange(next: DatePrecision) {
    if (!value) {
      onChange(null, next);
      return;
    }
    const precisionRank: Record<DatePrecision, number> = { year: 0, month: 1, day: 2 };
    if (precisionRank[next] > precisionRank[currentPrecision]) {
      // Augmenter la precision exige une nouvelle saisie : ni janvier ni le
      // premier du mois ne doivent devenir une information utilisateur.
      onChange(null, next);
      return;
    }
    const visible = next === "year" ? value.slice(0, 4) : next === "month" ? value.slice(0, 7) : value.slice(0, 10);
    onChange(technicalValue(visible, next), next);
  }

  const inputType = currentPrecision === "day" ? "date" : currentPrecision === "month" ? "month" : "number";

  return (
    <FormField label={label} htmlFor={id} hint={hint} error={error}>
      <div className={styles.row}>
        <Input
          id={id}
          type={inputType}
          min={currentPrecision === "year" ? 1900 : undefined}
          max={currentPrecision === "year" ? 2200 : undefined}
          inputMode={currentPrecision === "year" ? "numeric" : undefined}
          value={inputValue(value, currentPrecision)}
          invalid={Boolean(error)}
          onChange={(event) => {
            const nextValue = technicalValue(event.target.value, currentPrecision);
            onChange(nextValue, currentPrecision);
          }}
        />
        <Select
          aria-label={`Précision de ${label.toLocaleLowerCase("fr")}`}
          value={currentPrecision}
          onChange={(event) => handlePrecisionChange(event.target.value as DatePrecision)}
          className={styles.precision}
        >
          <option value="day">Jour</option>
          <option value="month">Mois</option>
          <option value="year">Année</option>
        </Select>
      </div>
    </FormField>
  );
}
