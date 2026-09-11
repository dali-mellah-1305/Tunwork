"use client";

import { useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { Select } from "@/components/ui/Select";
import { Textarea } from "@/components/ui/Textarea";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { aiService } from "@/services/ai";
import { ApiError } from "@/types";
import type { AiExperienceLevel, AiGenerateSuggestion, SummaryStyle } from "@/types/ai";
import { newGenerationId } from "@/utils/generationId";
import { quotaToastMessage } from "@/utils/quotaMessage";
import styles from "./AiAssistantModal.module.css";

const EXPERIENCE_LEVELS: { value: AiExperienceLevel; label: string }[] = [
  { value: "etudiant", label: "Étudiant" },
  { value: "junior", label: "Junior" },
  { value: "confirme", label: "Confirmé" },
  { value: "senior", label: "Senior" },
  { value: "manager", label: "Manager / direction" },
];

const STYLE_OPTIONS: { value: SummaryStyle; label: string }[] = [
  { value: "professionnel", label: "Professionnel" },
  { value: "moderne", label: "Moderne" },
  { value: "concis", label: "Concis" },
  { value: "dynamique", label: "Impactant" },
  { value: "technique", label: "Technique" },
];

function suggestionTargetLabel(target: string): string {
  if (target === "summary") return "Profil professionnel";
  if (target.startsWith("experience:")) {
    const index = Number(target.split(":")[1]);
    return `Expérience #${index + 1}`;
  }
  return target;
}

interface AiAssistantModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export function AiAssistantModal({ isOpen, onClose }: AiAssistantModalProps) {
  const { cv, updateCore, updateExperiences } = useCvEditor();
  const { showToast } = useToast();

  const [targetJobTitle, setTargetJobTitle] = useState("");
  const [experienceLevel, setExperienceLevel] = useState<AiExperienceLevel | "">("");
  const [sector, setSector] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [style, setStyle] = useState<SummaryStyle>("professionnel");

  const [isGenerating, setIsGenerating] = useState(false);
  const [result, setResult] = useState<{ suggestions: AiGenerateSuggestion[]; flags: string[] } | null>(null);
  const [appliedTargets, setAppliedTargets] = useState<Set<string>>(new Set());
  const [quotaBlocked, setQuotaBlocked] = useState(false);

  if (!cv) return null;

  async function handleGenerate() {
    setIsGenerating(true);
    setResult(null);
    setQuotaBlocked(false);
    try {
      const response = await aiService.generate(
        {
          cv_id: cv!.id,
          target_job_title: targetJobTitle || undefined,
          experience_level: experienceLevel || undefined,
          sector: sector || undefined,
          target_job_description: jobDescription || undefined,
          style,
        },
        newGenerationId()
      );
      setResult(response);
      setAppliedTargets(new Set());
      if (response.quota) {
        showToast(quotaToastMessage(response.quota), "success");
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 429) {
        setQuotaBlocked(true);
        showToast(error.message, "error");
      } else if (error instanceof ApiError && error.status === 503) {
        showToast("Le service IA est momentanément indisponible.", "error");
      } else {
        showToast(error instanceof ApiError ? error.message : "Échec de la génération.", "error");
      }
    } finally {
      setIsGenerating(false);
    }
  }

  function applySuggestion(item: AiGenerateSuggestion) {
    if (item.target === "summary") {
      updateCore({ professional_summary: item.suggestion });
    } else if (item.target.startsWith("experience:")) {
      const index = Number(item.target.split(":")[1]);
      updateExperiences(
        cv!.experiences.map((experience, i) => (i === index ? { ...experience, description: item.suggestion } : experience))
      );
    }
    setAppliedTargets((current) => new Set(current).add(item.target));
  }

  function handleClose() {
    setResult(null);
    onClose();
  }

  return (
    <Modal isOpen={isOpen} onClose={handleClose} title="Générer mon CV avec l'IA" size="lg">
      <div className={styles.form}>
        <FormField label="Poste ciblé" htmlFor="ai-target-job" hint="Optionnel">
          <Input
            id="ai-target-job"
            placeholder="Ex. Développeuse Full Stack"
            value={targetJobTitle}
            onChange={(event) => setTargetJobTitle(event.target.value)}
          />
        </FormField>

        <div className={styles.grid}>
          <FormField label="Niveau d'expérience" htmlFor="ai-level" hint="Optionnel">
            <Select
              id="ai-level"
              value={experienceLevel}
              onChange={(event) => setExperienceLevel(event.target.value as AiExperienceLevel | "")}
            >
              <option value="">—</option>
              {EXPERIENCE_LEVELS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField label="Secteur" htmlFor="ai-sector" hint="Optionnel">
            <Input id="ai-sector" value={sector} onChange={(event) => setSector(event.target.value)} />
          </FormField>
        </div>

        <FormField label="Style souhaité" htmlFor="ai-style">
          <Select id="ai-style" value={style} onChange={(event) => setStyle(event.target.value as SummaryStyle)}>
            {STYLE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </FormField>

        <FormField
          label="Offre d'emploi ciblée"
          htmlFor="ai-job-description"
          hint="Optionnel — coller l'offre pour un contenu plus pertinent, ou continuer sans."
        >
          <Textarea
            id="ai-job-description"
            rows={4}
            maxLength={5000}
            value={jobDescription}
            onChange={(event) => setJobDescription(event.target.value)}
          />
        </FormField>

        <Button type="button" onClick={handleGenerate} isLoading={isGenerating} disabled={quotaBlocked} fullWidth>
          <span aria-hidden="true">✨</span> Générer les suggestions
        </Button>
        {isGenerating ? (
          <p className={styles.generatingHint}>
            La génération peut prendre une à deux minutes — merci de patienter sans fermer cette fenêtre.
          </p>
        ) : null}

        {result ? (
          <div className={styles.results}>
            {result.flags.length > 0 ? (
              <Alert variant="info">
                Éléments à compléter : {result.flags.join(" ")}
              </Alert>
            ) : null}

            {result.suggestions.map((item) => {
              const isApplied = appliedTargets.has(item.target);
              return (
                <div key={item.target} className={styles.suggestionCard}>
                  <div className={styles.suggestionHeader}>
                    <span className={styles.suggestionTarget}>{suggestionTargetLabel(item.target)}</span>
                    {isApplied ? (
                      <span className={styles.appliedBadge}>Appliqué</span>
                    ) : (
                      <Button type="button" small onClick={() => applySuggestion(item)}>
                        Accepter
                      </Button>
                    )}
                  </div>
                  <p className={styles.suggestionText}>{item.suggestion}</p>
                </div>
              );
            })}
          </div>
        ) : null}
      </div>
    </Modal>
  );
}
