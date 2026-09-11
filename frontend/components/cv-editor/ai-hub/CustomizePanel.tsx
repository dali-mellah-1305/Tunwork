"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { Textarea } from "@/components/ui/Textarea";
import { ProposalList } from "@/components/cv-editor/shared/ProposalList";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvImproveService } from "@/services/cvImprove";
import { ApiError } from "@/types";
import type { ImproveResult } from "@/types/cvImprove";
import { newGenerationId } from "@/utils/generationId";
import { quotaToastMessage } from "@/utils/quotaMessage";
import styles from "./CustomizePanel.module.css";

const ALL_SECTIONS = ["headline", "summary", "experiences", "education", "projects", "custom"];

const SUGGESTIONS = [
  "Rends mon CV plus professionnel",
  "Raccourcis mon CV",
  "Améliore mon résumé",
  "Mets davantage en avant mon expérience",
  "Rends les descriptions plus percutantes",
  "Adapte le ton à un poste de manager",
  "Simplifie le vocabulaire",
  "Mets davantage en avant mes compétences techniques",
];

type Step = "form" | "loading" | "result";

/**
 * Bouton 4 - Personnaliser avec l'IA. Point d'entree unique pour une
 * instruction libre : reutilise le pipeline `free_note` deja protege contre
 * l'injection de prompt (`improve_system_prompt`), sans qu'aucune option du
 * catalogue ne soit cochee.
 */
export function CustomizePanel({ onClose }: { onClose: () => void }) {
  const { cv, applyProposals } = useCvEditor();
  const { showToast } = useToast();

  const [instruction, setInstruction] = useState("");
  const [step, setStep] = useState<Step>("form");
  const [isApplying, setIsApplying] = useState(false);
  const [result, setResult] = useState<ImproveResult | null>(null);
  const [quotaBlocked, setQuotaBlocked] = useState(false);

  async function run() {
    if (!instruction.trim()) return;
    setQuotaBlocked(false);
    setStep("loading");
    try {
      const response = await cvImproveService.improveContent(
        cv!.id,
        {
          sections: ALL_SECTIONS,
          options: [],
          free_note: instruction.trim(),
        },
        newGenerationId()
      );
      setResult(response);
      setStep("result");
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
        showToast(error instanceof ApiError ? error.message : "L'analyse a échoué.", "error");
      }
      setStep("form");
    }
  }

  async function handleApply(proposalIds: string[]) {
    if (!result) return;
    setIsApplying(true);
    try {
      const applied = await applyProposals(result.proposals, proposalIds, "content");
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
        <span>Application de votre instruction — cela peut prendre une à deux minutes…</span>
      </div>
    );
  }

  if (step === "result" && result) {
    return (
      <div className={styles.root}>
        {!result.ai_available ? (
          <p className={styles.offlineNotice}>L&rsquo;assistant est momentanément indisponible.</p>
        ) : null}

        {result.missing_info.length > 0 ? (
          <div className={styles.missingInfo}>
            <span className={styles.missingTitle}>
              Informations manquantes — l&rsquo;assistant préfère demander plutôt qu&rsquo;inventer
            </span>
            <ul className={styles.missingList}>
              {result.missing_info.map((item, index) => (
                <li key={index}>{item.question}</li>
              ))}
            </ul>
          </div>
        ) : null}

        <ProposalList proposals={result.proposals} isApplying={isApplying} onApply={handleApply} onRegenerate={run} onCancel={onClose} />
      </div>
    );
  }

  return (
    <div className={styles.root}>
      <p className={styles.question}>Que souhaitez-vous améliorer dans votre CV ?</p>

      <div className={styles.chips}>
        {SUGGESTIONS.map((suggestion) => (
          <button
            key={suggestion}
            type="button"
            className={styles.chip}
            onClick={() => setInstruction(suggestion)}
          >
            {suggestion}
          </button>
        ))}
      </div>

      <Textarea
        rows={4}
        maxLength={200}
        placeholder='Ex. "Je souhaite postuler comme Senior Product Manager. Mets davantage en avant mon expérience de management et mes réalisations produit."'
        value={instruction}
        onChange={(event) => setInstruction(event.target.value)}
      />

      <div className={styles.footer}>
        <Button type="button" variant="ghost" onClick={onClose}>
          Annuler
        </Button>
        <div className={styles.spacer} />
        <Button type="button" onClick={run} disabled={!instruction.trim() || quotaBlocked}>
          Envoyer
        </Button>
      </div>
    </div>
  );
}
