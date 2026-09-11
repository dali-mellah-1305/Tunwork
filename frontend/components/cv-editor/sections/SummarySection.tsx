"use client";

import { useState } from "react";
import { Select } from "@/components/ui/Select";
import { useCvEditor } from "@/hooks/useCvEditor";
import { AiMicroActionButton } from "../ai/AiMicroActionButton";
import { AiSuggestionDiffPanel } from "../ai/AiSuggestionDiffPanel";
import { RestorePreviousLink } from "../ai/RestorePreviousLink";
import { DebouncedTextField } from "../fields/DebouncedTextField";
import styles from "./SummarySection.module.css";

const SUMMARY_MAX_LENGTH = 2000;
const IMPORT_WARNING_HINT = "⚠ Extrait automatiquement de votre CV importé — vérifiez ce texte.";

export function SummarySection() {
  const { cv, updateCore, importFieldWarnings } = useCvEditor();
  const [suggestion, setSuggestion] = useState<string | null>(null);
  const [previousText, setPreviousText] = useState<string | null>(null);

  if (!cv) return null;

  const currentText = cv.professional_summary ?? "";
  const summaryNeedsReview = importFieldWarnings?.summaryFields.includes("professional_summary") ?? false;
  const objectiveNeedsReview = importFieldWarnings?.summaryFields.includes("professional_objective") ?? false;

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
        hint={objectiveNeedsReview ? IMPORT_WARNING_HINT : undefined}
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

      <DebouncedTextField
        id="summary-text"
        label="Résumé"
        value={currentText}
        onCommit={(value) => updateCore({ professional_summary: value || null })}
        multiline
        rows={7}
        maxLength={SUMMARY_MAX_LENGTH}
        hint={
          summaryNeedsReview
            ? `${IMPORT_WARNING_HINT} (${currentText.length} / ${SUMMARY_MAX_LENGTH} caractères)`
            : `${currentText.length} / ${SUMMARY_MAX_LENGTH} caractères`
        }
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
