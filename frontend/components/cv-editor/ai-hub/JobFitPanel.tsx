"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import { Textarea } from "@/components/ui/Textarea";
import { ProposalList } from "@/components/cv-editor/shared/ProposalList";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvService } from "@/services/cv";
import { cvImproveService } from "@/services/cvImprove";
import { ApiError } from "@/types";
import type { AtsAnalysisResponse } from "@/types/ats";
import type { ImproveResult } from "@/types/cvImprove";
import { newGenerationId } from "@/utils/generationId";
import { quotaToastMessage } from "@/utils/quotaMessage";
import styles from "./JobFitPanel.module.css";

const ALL_SECTIONS = ["headline", "summary", "experiences", "education", "projects", "custom"];

type Step = "form" | "loading" | "result";

/**
 * Bouton 2 - Adapter à une offre d'emploi. Compare le CV a l'offre collee et
 * priorise/reformule en consequence ; toute competence demandee mais absente
 * des donnees du candidat est seulement signalee (`missing_info`), jamais
 * ajoutee - meme regle anti-invention que les autres boutons.
 */
export function JobFitPanel({ onClose }: { onClose: () => void }) {
  const { cv, applyProposals } = useCvEditor();
  const { showToast } = useToast();

  const [targetRole, setTargetRole] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [step, setStep] = useState<Step>("form");
  const [isApplying, setIsApplying] = useState(false);
  const [match, setMatch] = useState<AtsAnalysisResponse | null>(null);
  const [result, setResult] = useState<ImproveResult | null>(null);
  const [quotaBlocked, setQuotaBlocked] = useState(false);
  // Verrou synchrone anti double-clic : ce bouton n'avait aucune garde (voir
  // 3_Essaies.md section G), a la difference du pattern deja etabli ailleurs
  // dans l'editeur (CvEditorContext.tsx, QuickImprovePanel.tsx).
  const isAnalyzingRef = useRef(false);

  async function handleAnalyze() {
    if (!jobDescription.trim() && !targetRole.trim()) {
      showToast("Collez une offre ou indiquez au moins l'intitulé du poste visé.", "info");
      return;
    }
    if (isAnalyzingRef.current) return;
    isAnalyzingRef.current = true;
    setQuotaBlocked(false);
    setStep("loading");
    try {
      const generationId = newGenerationId();
      const [matchResult, improveResult] = await Promise.all([
        jobDescription.trim() ? cvService.analyzeAts(cv!.id, jobDescription) : Promise.resolve(null),
        cvImproveService.improveContent(
          cv!.id,
          {
            sections: ALL_SECTIONS,
            options: [],
            job_description: jobDescription.trim() || undefined,
            target_role: targetRole.trim() || undefined,
          },
          generationId
        ),
      ]);
      setMatch(matchResult);
      setResult(improveResult);
      setStep("result");
      if (improveResult.quota) {
        showToast(quotaToastMessage(improveResult.quota), "success");
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 429) {
        setQuotaBlocked(true);
        showToast(error.message, "error");
      } else if (error instanceof ApiError && error.status === 503) {
        showToast("Le service IA est momentanément indisponible.", "error");
      } else {
        showToast(error instanceof ApiError ? error.message : "L'analyse a échoué.", "error");
      }
      setStep("form");
    } finally {
      isAnalyzingRef.current = false;
    }
  }

  async function handleApply(proposalIds: string[]) {
    if (!result) return;
    setIsApplying(true);
    try {
      const applied = await applyProposals(result.proposals, proposalIds, "job_fit");
      showToast(`${applied.applied.length} modification(s) appliquée(s).`, "success");
      onClose();
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "L'application a échoué.", "error");
    } finally {
      setIsApplying(false);
    }
  }

  if (step === "loading") {
    return (
      <div className={styles.loading}>
        <Spinner size={22} />
        <span>Comparaison de votre CV à l&rsquo;offre — cela peut prendre une à deux minutes…</span>
      </div>
    );
  }

  if (step === "result" && result) {
    return (
      <div className={styles.root}>
        {match ? (
          <div className={styles.matchBanner}>
            {match.matched_keywords.length > 0 ? (
              <div className={styles.keywordBlock}>
                <span className={styles.keywordLabel}>Mots-clés déjà couverts</span>
                <div className={styles.tagRow}>
                  {match.matched_keywords.map((keyword) => (
                    <span key={keyword} className={[styles.tag, styles.tagMatched].join(" ")}>
                      {keyword}
                    </span>
                  ))}
                </div>
              </div>
            ) : null}
            {match.missing_keywords.length > 0 ? (
              <div className={styles.keywordBlock}>
                <span className={styles.keywordLabel}>Mots-clés absents du CV</span>
                <div className={styles.tagRow}>
                  {match.missing_keywords.map((keyword) => (
                    <span key={keyword} className={[styles.tag, styles.tagMissing].join(" ")}>
                      {keyword}
                    </span>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        ) : null}

        {!result.ai_available ? (
          <p className={styles.offlineNotice}>L&rsquo;assistant est momentanément indisponible.</p>
        ) : null}

        {result.missing_info.length > 0 ? (
          <div className={styles.missingInfo}>
            <span className={styles.missingTitle}>
              Compétences demandées mais absentes de votre profil — jamais ajoutées automatiquement
            </span>
            <ul className={styles.missingList}>
              {result.missing_info.map((item, index) => (
                <li key={index}>{item.question}</li>
              ))}
            </ul>
          </div>
        ) : null}

        <ProposalList
          proposals={result.proposals}
          isApplying={isApplying}
          onApply={handleApply}
          onRegenerate={handleAnalyze}
          onCancel={onClose}
        />
      </div>
    );
  }

  return (
    <div className={styles.root}>
      <FormField label="Intitulé du poste visé" htmlFor="job-fit-role" hint="Optionnel si vous collez l'offre complète">
        <Input
          id="job-fit-role"
          placeholder="Ex. Développeuse Full Stack Senior"
          value={targetRole}
          onChange={(event) => setTargetRole(event.target.value)}
        />
      </FormField>

      <FormField label="Offre d'emploi" htmlFor="job-fit-description" hint="Collez le texte de l'offre pour un résultat plus précis">
        <Textarea
          id="job-fit-description"
          rows={8}
          maxLength={5000}
          value={jobDescription}
          onChange={(event) => setJobDescription(event.target.value)}
        />
      </FormField>

      <div className={styles.footer}>
        <Button type="button" variant="ghost" onClick={onClose}>
          Annuler
        </Button>
        <div className={styles.spacer} />
        <Button type="button" onClick={handleAnalyze} disabled={quotaBlocked}>
          Analyser l&rsquo;offre
        </Button>
      </div>
    </div>
  );
}
