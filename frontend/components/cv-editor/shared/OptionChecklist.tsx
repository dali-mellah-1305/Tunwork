"use client";

import type { CatalogGroup } from "@/types/cvImprove";
import styles from "./OptionChecklist.module.css";

interface OptionChecklistProps {
  groups: CatalogGroup[];
  selected: Set<string>;
  onToggle: (key: string, selected: boolean) => void;
  disabled?: boolean;
  idPrefix: string;
}

/**
 * Groupes de cases à cocher construits à partir du catalogue servi par l'API.
 *
 * Le candidat choisit dans une liste d'options prédéfinies plutôt que
 * d'écrire ce qu'il veut : les intentions envoyées à l'assistant sont alors
 * non ambiguës, et le candidat découvre ce qu'il est possible de demander.
 */
export function OptionChecklist({
  groups,
  selected,
  onToggle,
  disabled = false,
  idPrefix,
}: OptionChecklistProps) {
  return (
    <div className={styles.root}>
      {groups.map((group) => (
        <div key={group.key} className={styles.group}>
          <div className={styles.groupHeader}>
            <h4 className={styles.groupTitle}>{group.label}</h4>
            {group.hint ? <span className={styles.groupHint}>{group.hint}</span> : null}
          </div>
          <div className={styles.options}>
            {group.options.map((option) => {
              const id = `${idPrefix}-${option.key}`;
              return (
                <label key={option.key} className={styles.option} htmlFor={id}>
                  <input
                    id={id}
                    type="checkbox"
                    checked={selected.has(option.key)}
                    disabled={disabled}
                    onChange={(event) => onToggle(option.key, event.target.checked)}
                  />
                  <span className={styles.optionText}>
                    {option.label}
                    {option.hint ? <span className={styles.optionHint}>{option.hint}</span> : null}
                  </span>
                  {option.deterministic ? <span className={styles.autoBadge}>auto</span> : null}
                </label>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}
