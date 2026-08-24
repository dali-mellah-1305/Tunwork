"use client";

import { useEffect, useState } from "react";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { isDateRangeValid, isValidOptionalUrl } from "@/utils/cvValidation";
import type { CvCertification } from "@/types/cv";
import { DatePrecisionField } from "../fields/DatePrecisionField";
import styles from "./ExperienceItemForm.module.css";

interface CertificationItemFormProps {
  item: CvCertification;
  onCommit: (item: CvCertification) => void;
}

export function CertificationItemForm({ item, onCommit }: CertificationItemFormProps) {
  const [local, setLocal] = useState(item);
  useEffect(() => setLocal(item), [item]);

  function set<K extends keyof CvCertification>(key: K, value: CvCertification[K]) {
    setLocal((current) => ({ ...current, [key]: value }));
  }

  function commit() {
    onCommit(local);
  }

  function commitDate(
    key: "issue_date" | "expiry_date",
    precisionKey: "issue_date_precision" | "expiry_date_precision",
    value: string | null,
    precision: CvCertification[typeof precisionKey]
  ) {
    const next = { ...local, [key]: value, [precisionKey]: precision };
    setLocal(next);
    onCommit(next);
  }

  const datesValid = isDateRangeValid(local.issue_date, local.expiry_date);
  const urlValid = isValidOptionalUrl(local.url);

  return (
    <div className={styles.grid}>
      <FormField label="Certification" htmlFor={`cert-name-${item.client_id}`}>
        <Input
          id={`cert-name-${item.client_id}`}
          value={local.name}
          onChange={(event) => set("name", event.target.value)}
          onBlur={commit}
        />
      </FormField>
      <FormField label="Organisme" htmlFor={`cert-issuer-${item.client_id}`}>
        <Input
          id={`cert-issuer-${item.client_id}`}
          value={local.issuer ?? ""}
          onChange={(event) => set("issuer", event.target.value || null)}
          onBlur={commit}
        />
      </FormField>
      <DatePrecisionField
        id={`cert-issue-${item.client_id}`}
        label="Date d'obtention"
        value={local.issue_date}
        precision={local.issue_date_precision}
        onChange={(value, precision) => commitDate("issue_date", "issue_date_precision", value, precision)}
      />
      <DatePrecisionField
        id={`cert-expiry-${item.client_id}`}
        label="Date d'expiration"
        value={local.expiry_date}
        precision={local.expiry_date_precision}
        hint="Optionnel"
        error={!datesValid ? "La date d'expiration doit être postérieure à l'obtention." : undefined}
        onChange={(value, precision) => commitDate("expiry_date", "expiry_date_precision", value, precision)}
      />
      <FormField label="Identifiant du certificat" htmlFor={`cert-id-${item.client_id}`} hint="Optionnel">
        <Input
          id={`cert-id-${item.client_id}`}
          value={local.credential_id ?? ""}
          onChange={(event) => set("credential_id", event.target.value || null)}
          onBlur={commit}
        />
      </FormField>
      <FormField
        label="URL du certificat"
        htmlFor={`cert-url-${item.client_id}`}
        hint="Optionnel"
        error={!urlValid ? "URL invalide (doit commencer par http:// ou https://)." : undefined}
      >
        <Input
          id={`cert-url-${item.client_id}`}
          value={local.url ?? ""}
          invalid={!urlValid}
          onChange={(event) => set("url", event.target.value || null)}
          onBlur={commit}
        />
      </FormField>
    </div>
  );
}
