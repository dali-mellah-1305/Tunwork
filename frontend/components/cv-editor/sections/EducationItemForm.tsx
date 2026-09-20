"use client";

import { useEffect, useState } from "react";
import { Checkbox } from "@/components/ui/Checkbox";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { isDateRangeValid } from "@/utils/cvValidation";
import { DESCRIPTION_CHAR_LIMIT, describeLengthHint, exceedsLineLimit } from "@/utils/descriptionLimits";
import type { CvEducation } from "@/types/cv";
import { DatePrecisionField } from "../fields/DatePrecisionField";
import { TagListField } from "../fields/TagListField";
import styles from "./ExperienceItemForm.module.css";

interface EducationItemFormProps {
  item: CvEducation;
  onCommit: (item: CvEducation) => void;
}

export function EducationItemForm({ item, onCommit }: EducationItemFormProps) {
  const [local, setLocal] = useState(item);

  useEffect(() => setLocal(item), [item]);

  function set<K extends keyof CvEducation>(key: K, value: CvEducation[K]) {
    setLocal((current) => ({ ...current, [key]: value }));
  }

  function commit() {
    onCommit(local);
  }

  function commitNow<K extends keyof CvEducation>(key: K, value: CvEducation[K]) {
    const next = { ...local, [key]: value };
    setLocal(next);
    onCommit(next);
  }

  function commitDate(
    key: "start_date" | "end_date",
    precisionKey: "start_date_precision" | "end_date_precision",
    value: string | null,
    precision: CvEducation[typeof precisionKey]
  ) {
    const next = { ...local, [key]: value, [precisionKey]: precision };
    setLocal(next);
    onCommit(next);
  }

  const datesValid = isDateRangeValid(local.start_date, local.end_date, local.is_current);

  return (
    <div>
      <div className={styles.grid}>
        <FormField label="Diplôme" htmlFor={`edu-degree-${item.client_id}`}>
          <Input
            id={`edu-degree-${item.client_id}`}
            value={local.degree}
            onChange={(event) => set("degree", event.target.value)}
            onBlur={commit}
          />
        </FormField>
        <FormField label="Établissement" htmlFor={`edu-institution-${item.client_id}`}>
          <Input
            id={`edu-institution-${item.client_id}`}
            value={local.institution}
            onChange={(event) => set("institution", event.target.value)}
            onBlur={commit}
          />
        </FormField>
        <FormField label="Domaine d'études" htmlFor={`edu-field-${item.client_id}`}>
          <Input
            id={`edu-field-${item.client_id}`}
            value={local.field_of_study ?? ""}
            onChange={(event) => set("field_of_study", event.target.value || null)}
            onBlur={commit}
          />
        </FormField>
        <FormField label="Mention" htmlFor={`edu-honors-${item.client_id}`}>
          <Input
            id={`edu-honors-${item.client_id}`}
            value={local.honors ?? ""}
            onChange={(event) => set("honors", event.target.value || null)}
            onBlur={commit}
          />
        </FormField>
        <FormField label="Ville" htmlFor={`edu-city-${item.client_id}`}>
          <Input
            id={`edu-city-${item.client_id}`}
            value={local.city ?? ""}
            onChange={(event) => set("city", event.target.value || null)}
            onBlur={commit}
          />
        </FormField>
        <FormField label="Pays" htmlFor={`edu-country-${item.client_id}`}>
          <Input
            id={`edu-country-${item.client_id}`}
            value={local.country ?? ""}
            onChange={(event) => set("country", event.target.value || null)}
            onBlur={commit}
          />
        </FormField>
        <div className={styles.currentField}>
          <Checkbox
            id={`edu-current-${item.client_id}`}
            label="Formation en cours"
            checked={local.is_current}
            onChange={(event) => {
              const checked = event.target.checked;
              const next = {
                ...local,
                is_current: checked,
                ...(checked ? { end_date: null, end_date_precision: null } : {}),
              };
              setLocal(next);
              onCommit(next);
            }}
          />
        </div>
        <DatePrecisionField
          id={`edu-start-${item.client_id}`}
          label="Date de début"
          value={local.start_date}
          precision={local.start_date_precision}
          onChange={(value, precision) => commitDate("start_date", "start_date_precision", value, precision)}
        />
        {!local.is_current ? (
          <DatePrecisionField
            id={`edu-end-${item.client_id}`}
            label="Date de fin"
            value={local.end_date}
            precision={local.end_date_precision}
            error={!datesValid ? "La date de fin doit être postérieure à la date de début." : undefined}
            onChange={(value, precision) => commitDate("end_date", "end_date_precision", value, precision)}
          />
        ) : null}
        <div className={styles.spanTwo}>
          <FormField
            label="Description"
            htmlFor={`edu-description-${item.client_id}`}
            error={
              exceedsLineLimit(local.description ?? "")
                ? "Ce texte dépasse ~2 lignes à l'affichage : il sera coupé dans l'aperçu et l'export. Raccourcissez-le."
                : undefined
            }
            hint={
              exceedsLineLimit(local.description ?? "") ? undefined : describeLengthHint(local.description ?? "")
            }
          >
            <Textarea
              id={`edu-description-${item.client_id}`}
              value={local.description ?? ""}
              rows={3}
              maxLength={DESCRIPTION_CHAR_LIMIT}
              onChange={(event) => set("description", event.target.value || null)}
              onBlur={commit}
            />
          </FormField>
        </div>
      </div>

      <TagListField
        id={`edu-projects-${item.client_id}`}
        label="Projets académiques importants"
        values={local.projects ?? []}
        onChange={(values) => commitNow("projects", values)}
        placeholder="Ajouter un projet et appuyer sur Entrée"
      />
    </div>
  );
}
