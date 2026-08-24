"use client";

import { useEffect, useState } from "react";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { isValidOptionalUrl } from "@/utils/cvValidation";
import type { CvCustomSectionEntry } from "@/types/cv";
import styles from "./ExperienceItemForm.module.css";

interface CustomSectionEntryFormProps {
  item: CvCustomSectionEntry;
  onCommit: (item: CvCustomSectionEntry) => void;
}

export function CustomSectionEntryForm({ item, onCommit }: CustomSectionEntryFormProps) {
  const [local, setLocal] = useState(item);
  useEffect(() => setLocal(item), [item]);

  function set<K extends keyof CvCustomSectionEntry>(key: K, value: CvCustomSectionEntry[K]) {
    setLocal((current) => ({ ...current, [key]: value }));
  }

  function commit() {
    onCommit(local);
  }

  const urlValid = isValidOptionalUrl(local.url);

  return (
    <div className={styles.grid}>
      <FormField label="Titre" htmlFor={`custom-title-${item.client_id}`}>
        <Input
          id={`custom-title-${item.client_id}`}
          value={local.title ?? ""}
          onChange={(event) => set("title", event.target.value || null)}
          onBlur={commit}
        />
      </FormField>
      <FormField label="Sous-titre" htmlFor={`custom-subtitle-${item.client_id}`} hint="Optionnel">
        <Input
          id={`custom-subtitle-${item.client_id}`}
          value={local.subtitle ?? ""}
          onChange={(event) => set("subtitle", event.target.value || null)}
          onBlur={commit}
        />
      </FormField>
      <FormField label="Organisation" htmlFor={`custom-org-${item.client_id}`} hint="Optionnel">
        <Input
          id={`custom-org-${item.client_id}`}
          value={local.organization ?? ""}
          onChange={(event) => set("organization", event.target.value || null)}
          onBlur={commit}
        />
      </FormField>
      <FormField label="Lieu" htmlFor={`custom-location-${item.client_id}`} hint="Optionnel">
        <Input
          id={`custom-location-${item.client_id}`}
          value={local.location ?? ""}
          onChange={(event) => set("location", event.target.value || null)}
          onBlur={commit}
        />
      </FormField>
      <FormField label="Date de début" htmlFor={`custom-start-${item.client_id}`} hint="Optionnel">
        <Input
          id={`custom-start-${item.client_id}`}
          type="date"
          value={local.start_date ?? ""}
          onChange={(event) => {
            const next = { ...local, start_date: event.target.value || null };
            setLocal(next);
            onCommit(next);
          }}
        />
      </FormField>
      <FormField label="Date de fin" htmlFor={`custom-end-${item.client_id}`} hint="Optionnel">
        <Input
          id={`custom-end-${item.client_id}`}
          type="date"
          value={local.end_date ?? ""}
          onChange={(event) => {
            const next = { ...local, end_date: event.target.value || null };
            setLocal(next);
            onCommit(next);
          }}
        />
      </FormField>
      <FormField
        label="URL"
        htmlFor={`custom-url-${item.client_id}`}
        hint="Optionnel"
        error={!urlValid ? "URL invalide (doit commencer par http:// ou https://)." : undefined}
      >
        <Input
          id={`custom-url-${item.client_id}`}
          value={local.url ?? ""}
          invalid={!urlValid}
          onChange={(event) => set("url", event.target.value || null)}
          onBlur={commit}
        />
      </FormField>
      <div className={styles.spanTwo}>
        <FormField label="Description" htmlFor={`custom-description-${item.client_id}`} hint="Optionnel">
          <Textarea
            id={`custom-description-${item.client_id}`}
            value={local.description ?? ""}
            rows={3}
            maxLength={3000}
            onChange={(event) => set("description", event.target.value || null)}
            onBlur={commit}
          />
        </FormField>
      </div>
    </div>
  );
}
