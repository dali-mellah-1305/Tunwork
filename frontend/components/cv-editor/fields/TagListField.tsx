"use client";

import { useState, type KeyboardEvent } from "react";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import styles from "./TagListField.module.css";

interface TagListFieldProps {
  id: string;
  label: string;
  values: string[];
  onChange: (values: string[]) => void;
  placeholder?: string;
  hint?: string;
}

/** Saisie de plusieurs elements courts (missions, technologies, ...) sous forme de tags. */
export function TagListField({ id, label, values, onChange, placeholder, hint }: TagListFieldProps) {
  const [draft, setDraft] = useState("");

  function commitDraft() {
    const trimmed = draft.trim();
    if (trimmed.length === 0) return;
    if (!values.includes(trimmed)) {
      onChange([...values, trimmed]);
    }
    setDraft("");
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      commitDraft();
    } else if (event.key === "Backspace" && draft.length === 0 && values.length > 0) {
      onChange(values.slice(0, -1));
    }
  }

  function removeAt(index: number) {
    onChange(values.filter((_, i) => i !== index));
  }

  return (
    <FormField label={label} htmlFor={id} hint={hint}>
      <div className={styles.wrapper}>
        {values.map((value, index) => (
          <span key={`${value}-${index}`} className={styles.tag}>
            {value}
            <button
              type="button"
              className={styles.remove}
              onClick={() => removeAt(index)}
              aria-label={`Retirer ${value}`}
            >
              ✕
            </button>
          </span>
        ))}
        <Input
          id={id}
          value={draft}
          placeholder={values.length === 0 ? placeholder : "Ajouter…"}
          className={styles.input}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={handleKeyDown}
          onBlur={commitDraft}
        />
      </div>
    </FormField>
  );
}
