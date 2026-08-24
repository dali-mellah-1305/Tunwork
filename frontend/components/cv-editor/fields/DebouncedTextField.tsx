"use client";

import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { useLocalValue } from "@/hooks/useLocalValue";

interface DebouncedTextFieldProps {
  id: string;
  label: string;
  value: string;
  onCommit: (value: string) => void;
  type?: string;
  placeholder?: string;
  hint?: string;
  error?: string;
  multiline?: boolean;
  rows?: number;
  maxLength?: number;
  disabled?: boolean;
}

/**
 * Champ texte/textarea qui ne propage sa valeur au CV partage (et donc au
 * reste de l'editeur / a la preview) qu'au blur, pas a chaque frappe — cf.
 * `useLocalValue`.
 */
export function DebouncedTextField({
  id,
  label,
  value,
  onCommit,
  type = "text",
  placeholder,
  hint,
  error,
  multiline = false,
  rows,
  maxLength,
  disabled,
}: DebouncedTextFieldProps) {
  const { local, setLocal, commit } = useLocalValue(value ?? "", onCommit);

  return (
    <FormField label={label} htmlFor={id} hint={hint} error={error}>
      {multiline ? (
        <Textarea
          id={id}
          value={local}
          placeholder={placeholder}
          rows={rows}
          maxLength={maxLength}
          disabled={disabled}
          invalid={Boolean(error)}
          onChange={(event) => setLocal(event.target.value)}
          onBlur={commit}
        />
      ) : (
        <Input
          id={id}
          type={type}
          value={local}
          placeholder={placeholder}
          maxLength={maxLength}
          disabled={disabled}
          invalid={Boolean(error)}
          onChange={(event) => setLocal(event.target.value)}
          onBlur={commit}
        />
      )}
    </FormField>
  );
}
