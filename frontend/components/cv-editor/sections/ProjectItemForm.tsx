"use client";

import { useEffect, useState } from "react";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { isDateRangeValid, isValidOptionalUrl } from "@/utils/cvValidation";
import { DESCRIPTION_CHAR_LIMIT, describeLengthHint, exceedsLineLimit } from "@/utils/descriptionLimits";
import type { CvProject } from "@/types/cv";
import { DatePrecisionField } from "../fields/DatePrecisionField";
import { TagListField } from "../fields/TagListField";
import styles from "./ExperienceItemForm.module.css";

interface ProjectItemFormProps {
  item: CvProject;
  onCommit: (item: CvProject) => void;
}

export function ProjectItemForm({ item, onCommit }: ProjectItemFormProps) {
  const [local, setLocal] = useState(item);
  useEffect(() => setLocal(item), [item]);

  function set<K extends keyof CvProject>(key: K, value: CvProject[K]) {
    setLocal((current) => ({ ...current, [key]: value }));
  }

  function commit() {
    onCommit(local);
  }

  function commitNow<K extends keyof CvProject>(key: K, value: CvProject[K]) {
    const next = { ...local, [key]: value };
    setLocal(next);
    onCommit(next);
  }

  function commitDate(
    key: "start_date" | "end_date",
    precisionKey: "start_date_precision" | "end_date_precision",
    value: string | null,
    precision: CvProject[typeof precisionKey]
  ) {
    const next = { ...local, [key]: value, [precisionKey]: precision };
    setLocal(next);
    onCommit(next);
  }

  const datesValid = isDateRangeValid(local.start_date, local.end_date);
  const urlValid = isValidOptionalUrl(local.url);
  const repoValid = isValidOptionalUrl(local.repository_url);

  return (
    <div>
      <div className={styles.grid}>
        <FormField label="Nom du projet" htmlFor={`proj-name-${item.client_id}`}>
          <Input
            id={`proj-name-${item.client_id}`}
            value={local.name}
            onChange={(event) => set("name", event.target.value)}
            onBlur={commit}
          />
        </FormField>
        <FormField label="Rôle" htmlFor={`proj-role-${item.client_id}`}>
          <Input
            id={`proj-role-${item.client_id}`}
            value={local.role ?? ""}
            onChange={(event) => set("role", event.target.value || null)}
            onBlur={commit}
          />
        </FormField>
        <FormField
          label="URL du projet"
          htmlFor={`proj-url-${item.client_id}`}
          error={!urlValid ? "URL invalide (doit commencer par http:// ou https://)." : undefined}
        >
          <Input
            id={`proj-url-${item.client_id}`}
            value={local.url ?? ""}
            invalid={!urlValid}
            onChange={(event) => set("url", event.target.value || null)}
            onBlur={commit}
          />
        </FormField>
        <FormField
          label="Dépôt GitHub"
          htmlFor={`proj-repo-${item.client_id}`}
          error={!repoValid ? "URL invalide (doit commencer par http:// ou https://)." : undefined}
        >
          <Input
            id={`proj-repo-${item.client_id}`}
            value={local.repository_url ?? ""}
            invalid={!repoValid}
            onChange={(event) => set("repository_url", event.target.value || null)}
            onBlur={commit}
          />
        </FormField>
        <DatePrecisionField
          id={`proj-start-${item.client_id}`}
          label="Date de début"
          value={local.start_date}
          precision={local.start_date_precision}
          hint="Optionnel"
          onChange={(value, precision) => commitDate("start_date", "start_date_precision", value, precision)}
        />
        <DatePrecisionField
          id={`proj-end-${item.client_id}`}
          label="Date de fin"
          value={local.end_date}
          precision={local.end_date_precision}
          hint="Optionnel"
          error={!datesValid ? "La date de fin doit être postérieure à la date de début." : undefined}
          onChange={(value, precision) => commitDate("end_date", "end_date_precision", value, precision)}
        />
        <div className={styles.spanTwo}>
          <FormField
            label="Description"
            htmlFor={`proj-description-${item.client_id}`}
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
              id={`proj-description-${item.client_id}`}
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
        id={`proj-technologies-${item.client_id}`}
        label="Technologies"
        values={local.technologies ?? []}
        onChange={(values) => commitNow("technologies", values)}
        placeholder="Ajouter une technologie et appuyer sur Entrée"
      />
      <TagListField
        id={`proj-achievements-${item.client_id}`}
        label="Réalisations principales"
        values={local.achievements ?? []}
        onChange={(values) => commitNow("achievements", values)}
        placeholder="Ajouter une réalisation et appuyer sur Entrée"
      />
    </div>
  );
}
