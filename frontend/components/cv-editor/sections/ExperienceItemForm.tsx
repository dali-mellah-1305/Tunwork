"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Checkbox } from "@/components/ui/Checkbox";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Spinner } from "@/components/ui/Spinner";
import { Textarea } from "@/components/ui/Textarea";
import { useToast } from "@/hooks/useToast";
import { aiService } from "@/services/ai";
import { ApiError } from "@/types";
import { isDateRangeValid } from "@/utils/cvValidation";
import type { CvExperience } from "@/types/cv";
import { AiMicroActionButton } from "../ai/AiMicroActionButton";
import { AiSuggestionDiffPanel } from "../ai/AiSuggestionDiffPanel";
import { RestorePreviousLink } from "../ai/RestorePreviousLink";
import { DatePrecisionField } from "../fields/DatePrecisionField";
import { TagListField } from "../fields/TagListField";
import styles from "./ExperienceItemForm.module.css";

const CONTRACT_TYPES: { value: string; label: string }[] = [
  { value: "cdi", label: "CDI" },
  { value: "cdd", label: "CDD" },
  { value: "stage", label: "Stage" },
  { value: "alternance", label: "Alternance" },
  { value: "freelance", label: "Freelance" },
  { value: "interim", label: "Intérim" },
  { value: "benevolat", label: "Bénévolat" },
  { value: "autre", label: "Autre" },
];

interface ExperienceItemFormProps {
  item: CvExperience;
  onCommit: (item: CvExperience) => void;
}

export function ExperienceItemForm({ item, onCommit }: ExperienceItemFormProps) {
  const [local, setLocal] = useState(item);
  const [isImproving, setIsImproving] = useState(false);
  const [suggestion, setSuggestion] = useState<string | null>(null);
  const [previousDescription, setPreviousDescription] = useState<string | null>(null);
  const { showToast } = useToast();

  useEffect(() => setLocal(item), [item]);

  function set<K extends keyof CvExperience>(key: K, value: CvExperience[K]) {
    setLocal((current) => ({ ...current, [key]: value }));
  }

  function commit() {
    onCommit(local);
  }

  async function handleImprove() {
    if (!local.description?.trim()) {
      showToast("Renseignez d'abord une description à améliorer.", "info");
      return;
    }
    setIsImproving(true);
    try {
      const response = await aiService.improveExperience({
        job_title: local.job_title,
        company: local.company,
        description: local.description ?? "",
        missions: local.missions,
        achievements: local.achievements,
      });
      setSuggestion(response.suggestion);
    } catch (error) {
      if (error instanceof ApiError && error.status === 503) {
        showToast("Le service IA est momentanément indisponible.", "error");
      } else {
        showToast(error instanceof ApiError ? error.message : "Échec de la suggestion IA.", "error");
      }
    } finally {
      setIsImproving(false);
    }
  }

  function acceptSuggestion(finalText: string) {
    setPreviousDescription(local.description ?? "");
    commitNow("description", finalText);
    setSuggestion(null);
  }

  function restorePrevious() {
    if (previousDescription === null) return;
    commitNow("description", previousDescription || null);
    setPreviousDescription(null);
  }

  function commitNow<K extends keyof CvExperience>(key: K, value: CvExperience[K]) {
    const next = { ...local, [key]: value };
    setLocal(next);
    onCommit(next);
  }

  function commitDate(
    key: "start_date" | "end_date",
    precisionKey: "start_date_precision" | "end_date_precision",
    value: string | null,
    precision: CvExperience[typeof precisionKey]
  ) {
    const next = { ...local, [key]: value, [precisionKey]: precision };
    setLocal(next);
    onCommit(next);
  }

  const datesValid = isDateRangeValid(local.start_date, local.end_date, local.is_current);

  return (
    <div>
      <div className={styles.grid}>
        <FormField label="Poste" htmlFor={`exp-title-${item.client_id}`}>
          <Input
            id={`exp-title-${item.client_id}`}
            value={local.job_title}
            onChange={(event) => set("job_title", event.target.value)}
            onBlur={commit}
          />
        </FormField>
        <FormField label="Entreprise" htmlFor={`exp-company-${item.client_id}`}>
          <Input
            id={`exp-company-${item.client_id}`}
            value={local.company}
            onChange={(event) => set("company", event.target.value)}
            onBlur={commit}
          />
        </FormField>
        <FormField label="Ville" htmlFor={`exp-city-${item.client_id}`}>
          <Input
            id={`exp-city-${item.client_id}`}
            value={local.city ?? ""}
            onChange={(event) => set("city", event.target.value || null)}
            onBlur={commit}
          />
        </FormField>
        <FormField label="Pays" htmlFor={`exp-country-${item.client_id}`}>
          <Input
            id={`exp-country-${item.client_id}`}
            value={local.country ?? ""}
            onChange={(event) => set("country", event.target.value || null)}
            onBlur={commit}
          />
        </FormField>
        <FormField label="Type de contrat" htmlFor={`exp-contract-${item.client_id}`}>
          <Select
            id={`exp-contract-${item.client_id}`}
            value={local.contract_type ?? ""}
            onChange={(event) =>
              commitNow("contract_type", (event.target.value || null) as CvExperience["contract_type"])
            }
          >
            <option value="">—</option>
            {CONTRACT_TYPES.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </FormField>
        <div className={styles.currentField}>
          <Checkbox
            id={`exp-current-${item.client_id}`}
            label="Poste actuel"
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
          id={`exp-start-${item.client_id}`}
          label="Date de début"
          value={local.start_date}
          precision={local.start_date_precision}
          onChange={(value, precision) => commitDate("start_date", "start_date_precision", value, precision)}
        />
        {!local.is_current ? (
          <DatePrecisionField
            id={`exp-end-${item.client_id}`}
            label="Date de fin"
            value={local.end_date}
            precision={local.end_date_precision}
            error={!datesValid ? "La date de fin doit être postérieure à la date de début." : undefined}
            onChange={(value, precision) => commitDate("end_date", "end_date_precision", value, precision)}
          />
        ) : null}
        <div className={styles.spanTwo}>
          <FormField label="Description" htmlFor={`exp-description-${item.client_id}`}>
            <Textarea
              id={`exp-description-${item.client_id}`}
              value={local.description ?? ""}
              rows={3}
              maxLength={3000}
              onChange={(event) => set("description", event.target.value || null)}
              onBlur={commit}
            />
          </FormField>
          <div className={styles.aiActions}>
            <Button type="button" variant="ghost" small onClick={handleImprove} disabled={isImproving}>
              {isImproving ? <Spinner size={14} /> : <span aria-hidden="true">✨</span>} Améliorer avec l&rsquo;IA
            </Button>
            <AiMicroActionButton text={local.description ?? ""} onSuggestion={setSuggestion} />
          </div>
          {suggestion !== null ? (
            <AiSuggestionDiffPanel
              suggestion={suggestion}
              onAccept={acceptSuggestion}
              onCancel={() => setSuggestion(null)}
            />
          ) : null}
          {previousDescription !== null ? <RestorePreviousLink onClick={restorePrevious} /> : null}
        </div>
      </div>

      <TagListField
        id={`exp-missions-${item.client_id}`}
        label="Missions"
        values={local.missions ?? []}
        onChange={(values) => commitNow("missions", values)}
        placeholder="Ajouter une mission et appuyer sur Entrée"
      />
      <TagListField
        id={`exp-achievements-${item.client_id}`}
        label="Réalisations"
        values={local.achievements ?? []}
        onChange={(values) => commitNow("achievements", values)}
        placeholder="Ajouter une réalisation et appuyer sur Entrée"
      />
      <TagListField
        id={`exp-technologies-${item.client_id}`}
        label="Technologies / outils"
        values={local.technologies ?? []}
        onChange={(values) => commitNow("technologies", values)}
        placeholder="Ajouter une technologie et appuyer sur Entrée"
      />
    </div>
  );
}
