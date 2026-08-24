"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { Spinner } from "@/components/ui/Spinner";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { aiService } from "@/services/ai";
import { ApiError } from "@/types";
import type { SummaryStyle } from "@/types/ai";
import { AiMicroActionButton } from "../ai/AiMicroActionButton";
import { AiSuggestionDiffPanel } from "../ai/AiSuggestionDiffPanel";
import { RestorePreviousLink } from "../ai/RestorePreviousLink";
import { DebouncedTextField } from "../fields/DebouncedTextField";
import styles from "./SummarySection.module.css";

const SUMMARY_MAX_LENGTH = 2000;

const STYLE_OPTIONS: { value: SummaryStyle; label: string }[] = [
  { value: "professionnel", label: "Professionnel" },
  { value: "concis", label: "Concis" },
  { value: "moderne", label: "Moderne" },
  { value: "dynamique", label: "Dynamique" },
  { value: "management", label: "Orienté management" },
  { value: "technique", label: "Orienté technique" },
];

export function SummarySection() {
  const { cv, updateCore } = useCvEditor();
  const { showToast } = useToast();
  const [style, setStyle] = useState<SummaryStyle>("professionnel");
  const [isGenerating, setIsGenerating] = useState(false);
  const [suggestion, setSuggestion] = useState<string | null>(null);
  const [previousText, setPreviousText] = useState<string | null>(null);

  if (!cv) return null;

  const currentText = cv.professional_summary ?? "";

  async function handleGenerate() {
    setIsGenerating(true);
    try {
      const response = await aiService.generateSummary(cv!.id, style);
      setSuggestion(response.suggestion);
    } catch (error) {
      if (error instanceof ApiError && error.status === 503) {
        showToast("Le service IA est momentanément indisponible.", "error");
      } else {
        showToast(error instanceof ApiError ? error.message : "Échec de la génération.", "error");
      }
    } finally {
      setIsGenerating(false);
    }
  }

  function acceptSuggestion(finalText: string) {
    setPreviousText(currentText);
    updateCore({ professional_summary: finalText });
    setSuggestion(null);
  }

  function restorePrevious() {
    if (previousText === null) return;
    updateCore({ professional_summary: previousText || null });
    setPreviousText(null);
  }

  return (
    <div className={styles.root}>
      <div className={styles.header}>
        <h2 className={styles.title}>Profil professionnel</h2>
        <p className={styles.description}>
          Un résumé court qui donne envie de lire la suite : qui vous êtes, ce que vous apportez, ce que vous
          visez.
        </p>
      </div>

      <div className={styles.targetGrid}>
        <DebouncedTextField
          id="target-job-title"
          label="Poste recherché"
          placeholder="Ex. Ingénieure logiciel senior"
          value={cv.target_job_title ?? ""}
          onCommit={(value) => updateCore({ target_job_title: value || null })}
        />
        <DebouncedTextField
          id="target-sector"
          label="Secteur ciblé"
          value={cv.target_sector ?? ""}
          onCommit={(value) => updateCore({ target_sector: value || null })}
        />
        <DebouncedTextField
          id="years-experience"
          label="Années d'expérience"
          type="number"
          value={cv.years_experience == null ? "" : String(cv.years_experience)}
          onCommit={(value) => {
            const parsed = Number(value);
            updateCore({
              years_experience: value && Number.isFinite(parsed) && parsed >= 0 && parsed <= 80 ? parsed : null,
            });
          }}
        />
        <label className={styles.experienceLevelField} htmlFor="target-experience-level">
          <span>Niveau ciblé</span>
          <Select
            id="target-experience-level"
            value={cv.target_experience_level ?? ""}
            onChange={(event) =>
              updateCore({
                target_experience_level: (event.target.value || null) as typeof cv.target_experience_level,
              })
            }
          >
            <option value="">Non renseigné</option>
            <option value="etudiant">Étudiant</option>
            <option value="junior">Junior</option>
            <option value="confirme">Confirmé</option>
            <option value="senior">Senior</option>
            <option value="manager">Manager</option>
          </Select>
        </label>
      </div>

      <DebouncedTextField
        id="professional-objective"
        label="Objectif professionnel"
        value={cv.professional_objective ?? ""}
        onCommit={(value) => updateCore({ professional_objective: value || null })}
        multiline
        rows={3}
        maxLength={2000}
      />

      <DebouncedTextField
        id="target-job-description"
        label="Description du poste recherché"
        value={cv.target_job_description ?? ""}
        onCommit={(value) => updateCore({ target_job_description: value || null })}
        multiline
        rows={3}
        maxLength={5000}
      />

      <div className={styles.aiRow}>
        <Select
          aria-label="Style du résumé"
          value={style}
          onChange={(event) => setStyle(event.target.value as SummaryStyle)}
          className={styles.styleSelect}
        >
          {STYLE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
        <Button type="button" variant="secondary" small onClick={handleGenerate} disabled={isGenerating}>
          {isGenerating ? <Spinner size={14} /> : <span aria-hidden="true">✨</span>} Générer avec l&rsquo;IA
        </Button>
      </div>

      <DebouncedTextField
        id="summary-text"
        label="Résumé"
        value={currentText}
        onCommit={(value) => updateCore({ professional_summary: value || null })}
        multiline
        rows={7}
        maxLength={SUMMARY_MAX_LENGTH}
        hint={`${currentText.length} / ${SUMMARY_MAX_LENGTH} caractères`}
      />

      <div className={styles.microActions}>
        <AiMicroActionButton text={currentText} onSuggestion={(text) => setSuggestion(text)} />
      </div>

      {suggestion !== null ? (
        <AiSuggestionDiffPanel
          suggestion={suggestion}
          onAccept={acceptSuggestion}
          onCancel={() => setSuggestion(null)}
        />
      ) : null}

      {previousText !== null ? <RestorePreviousLink onClick={restorePrevious} /> : null}
    </div>
  );
}
