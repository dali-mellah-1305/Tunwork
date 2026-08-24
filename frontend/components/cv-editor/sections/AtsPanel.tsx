"use client";

import { useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Textarea } from "@/components/ui/Textarea";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvService } from "@/services/cv";
import { ApiError } from "@/types";
import type { AtsAnalysisResponse } from "@/types/ats";
import styles from "./AtsPanel.module.css";

function scoreLabel(score: number): string {
  if (score >= 80) return "Très bon";
  if (score >= 60) return "Correct";
  if (score >= 40) return "À améliorer";
  return "Insuffisant";
}

export function AtsPanel() {
  const { cv } = useCvEditor();
  const { showToast } = useToast();
  const [jobDescription, setJobDescription] = useState("");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [result, setResult] = useState<AtsAnalysisResponse | null>(null);

  if (!cv) return null;

  async function handleAnalyze() {
    setIsAnalyzing(true);
    try {
      const response = await cvService.analyzeAts(cv!.id, jobDescription);
      setResult(response);
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "Échec de l'analyse.", "error");
    } finally {
      setIsAnalyzing(false);
    }
  }

  return (
    <div className={styles.root}>
      <div className={styles.header}>
        <h2 className={styles.title}>Analyse ATS</h2>
        <p className={styles.description}>
          Évaluez la compatibilité de votre CV avec les systèmes de tri automatique (ATS). Ce score est indicatif :
          il n&rsquo;offre aucune garantie d&rsquo;être recruté.
        </p>
      </div>

      <FormField
        label="Offre d'emploi ciblée"
        htmlFor="ats-job-description"
        hint="Optionnel — comparez votre CV aux mots-clés de l'offre, ou lancez l'analyse sans offre."
      >
        <Textarea
          id="ats-job-description"
          rows={4}
          maxLength={5000}
          value={jobDescription}
          onChange={(event) => setJobDescription(event.target.value)}
        />
      </FormField>

      <Button type="button" onClick={handleAnalyze} isLoading={isAnalyzing}>
        Analyser mon CV
      </Button>

      {result ? (
        <div className={styles.results}>
          <div className={styles.scoreRow}>
            <div className={styles.scoreCircle}>{result.score}</div>
            <div>
              <p className={styles.scoreLabel}>{scoreLabel(result.score)}</p>
              <p className={styles.scoreHint}>Score indicatif, pas une garantie de recrutement.</p>
            </div>
          </div>

          {result.missing_sections.length > 0 ? (
            <Alert variant="info">
              Sections à compléter : {result.missing_sections.join(", ")}.
            </Alert>
          ) : null}

          <div className={styles.checksGrid}>
            <div className={styles.checkItem}>
              <span aria-hidden="true">{result.has_quantified_results ? "✓" : "✕"}</span>
              Résultats chiffrés présents
            </div>
            <div className={styles.checkItem}>
              <span aria-hidden="true">{result.chronology_consistent ? "✓" : "✕"}</span>
              Chronologie cohérente
            </div>
          </div>

          <p className={styles.feedback}>{result.length_feedback}</p>
          <p className={styles.feedback}>{result.readability_feedback}</p>

          {result.matched_keywords.length > 0 ? (
            <div className={styles.keywordBlock}>
              <span className={styles.keywordLabel}>Mots-clés trouvés</span>
              <div className={styles.tagRow}>
                {result.matched_keywords.map((keyword) => (
                  <span key={keyword} className={[styles.tag, styles.tagMatched].join(" ")}>
                    {keyword}
                  </span>
                ))}
              </div>
            </div>
          ) : null}

          {result.missing_keywords.length > 0 ? (
            <div className={styles.keywordBlock}>
              <span className={styles.keywordLabel}>Mots-clés manquants</span>
              <div className={styles.tagRow}>
                {result.missing_keywords.map((keyword) => (
                  <span key={keyword} className={[styles.tag, styles.tagMissing].join(" ")}>
                    {keyword}
                  </span>
                ))}
              </div>
            </div>
          ) : null}

          <div className={styles.recommendations}>
            <span className={styles.keywordLabel}>Recommandations</span>
            <ul className={styles.recommendationList}>
              {result.recommendations.map((recommendation, index) => (
                <li key={index}>{recommendation}</li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}
    </div>
  );
}
