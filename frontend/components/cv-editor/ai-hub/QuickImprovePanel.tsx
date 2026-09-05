"use client";

import { useEffect, useState } from "react";
import { Spinner } from "@/components/ui/Spinner";
import { ProposalList } from "@/components/cv-editor/shared/ProposalList";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvImproveService } from "@/services/cvImprove";
import { ApiError } from "@/types";
import type { CheckedProposal } from "@/types/cvVersion";
import styles from "./QuickImprovePanel.module.css";

const ALL_SECTIONS = ["headline", "summary", "experiences", "education", "projects", "custom"];

// Options non-deterministes retenues par defaut pour "un clic, sans reflechir
// aux details" : redaction/impact (Contenu) + style d'ecriture (Forme). Le
// catalogue complet reste accessible via "Personnaliser les options".
const DEFAULT_CONTENT_OPTIONS = ["action_verbs", "achievements", "highlight_results", "punchy", "summary", "remove_redundancy", "remove_filler"];
const DEFAULT_FORM_OPTIONS = ["passive_voice", "filler_words", "empty_qualifiers", "verb_repetition", "standalone_bullets", "verb_tenses"];

interface QuickImprovePanelProps {
  onClose: () => void;
  onAdvanced: () => void;
}

interface MergedResult {
  proposals: CheckedProposal[];
  missing_info: { target: string; question: string }[];
  ai_available: boolean;
}

/**
 * Bouton 1 - Améliorer avec l'IA. Lance en un clic le meilleur sous-ensemble
 * des catalogues Contenu et Forme existants (impact/rédaction + style), sans
 * demander au candidat de choisir des options au préalable — "Personnaliser
 * les options" reste accessible pour qui veut affiner.
 */
export function QuickImprovePanel({ onClose, onAdvanced }: QuickImprovePanelProps) {
  const { cv, applyProposals } = useCvEditor();
  const { showToast } = useToast();

  const [isRunning, setIsRunning] = useState(true);
  const [isApplying, setIsApplying] = useState(false);
  const [result, setResult] = useState<MergedResult | null>(null);

  useEffect(() => {
    run();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function run() {
    setIsRunning(true);
    setResult(null);
    try {
      const [contentCatalog, formCatalog] = await Promise.all([
        cvImproveService.contentCatalog(cv!.id),
        cvImproveService.formCatalog(cv!.id),
      ]);
      const contentKeys = contentCatalog.groups.flatMap((group) => group.options);
      const formKeys = formCatalog.groups.flatMap((group) => group.options);

      const contentOptions = [
        ...contentKeys.filter((option) => option.deterministic).map((option) => option.key),
        ...DEFAULT_CONTENT_OPTIONS.filter((key) => contentKeys.some((option) => option.key === key)),
      ];
      const formOptions = [
        ...formKeys.filter((option) => option.deterministic).map((option) => option.key),
        ...DEFAULT_FORM_OPTIONS.filter((key) => formKeys.some((option) => option.key === key)),
      ];

      const [contentResult, formResult] = await Promise.all([
        cvImproveService.improveContent(cv!.id, { sections: ALL_SECTIONS, options: contentOptions }),
        cvImproveService.improveForm(cv!.id, { sections: ALL_SECTIONS, options: formOptions }),
      ]);

      setResult({
        proposals: [...contentResult.proposals, ...formResult.proposals],
        missing_info: [...contentResult.missing_info, ...formResult.missing_info],
        ai_available: contentResult.ai_available && formResult.ai_available,
      });
    } catch (error) {
      if (error instanceof ApiError && error.status === 503) {
        showToast("Le service IA est momentanément indisponible.", "error");
      } else {
        showToast(error instanceof ApiError ? error.message : "L'analyse a échoué.", "error");
      }
    } finally {
      setIsRunning(false);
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

  if (isRunning) {
    return (
      <div className={styles.loading}>
        <Spinner size={22} />
        <span>Analyse de votre CV en cours — cela peut prendre une à deux minutes…</span>
      </div>
    );
  }

  if (!result) return null;

  return (
    <div className={styles.root}>
      {!result.ai_available ? (
        <p className={styles.offlineNotice}>
          L&rsquo;assistant est momentanément indisponible : seules les corrections automatiques de cohérence sont
          proposées ci-dessous.
        </p>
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

      <ProposalList
        proposals={result.proposals}
        isApplying={isApplying}
        onApply={handleApply}
        onRegenerate={run}
        onCancel={onClose}
      />

      <button type="button" className={styles.advancedLink} onClick={onAdvanced}>
        Personnaliser les options →
      </button>
    </div>
  );
}
