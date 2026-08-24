"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { CvDocument } from "@/components/cv-preview/CvDocument";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvService } from "@/services/cv";
import { ApiError } from "@/types";
import { getMissingHighlights } from "@/utils/cvCompleteness";
import styles from "./CvReviewPanel.module.css";

interface CvReviewPanelProps {
  onEdit: () => void;
  onOpenAts?: () => void;
}

/**
 * Etape de verification finale, commune au parcours manuel et au parcours
 * import (les deux convergent vers le meme modele `Cv`, donc vers la meme
 * etape de revue) : reutilise `CvDocument` tel quel plutot que de reconstruire
 * un second rendu "resume de CV".
 */
export function CvReviewPanel({ onEdit, onOpenAts }: CvReviewPanelProps) {
  const { cv } = useCvEditor();
  const router = useRouter();
  const { showToast } = useToast();
  const [isConfirming, setIsConfirming] = useState(false);

  if (!cv) return null;

  const missing = getMissingHighlights(cv);

  function handleDownloadPdf() {
    // Le seul export PDF du produit : impression navigateur de l'apercu deja
    // affiche ci-dessous (meme mecanisme que PreviewPane). Pas de generation
    // PDF dediee - n'en invente pas une ici.
    window.print();
  }

  async function handleConfirm() {
    setIsConfirming(true);
    try {
      // Ecriture immediate (pas via le canal debounce) : une confirmation
      // explicite doit etre enregistree avant de quitter la page.
      await cvService.update(cv!.id, { status: "completed" });
      showToast("Informations confirmées. Votre CV reste modifiable à tout moment.", "success");
      router.push("/dashboard");
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "Échec de la confirmation.", "error");
    } finally {
      setIsConfirming(false);
    }
  }

  return (
    <div className={styles.root}>
      <div className={styles.header}>
        <h2 className={styles.title}>Aperçu final</h2>
        <p className={styles.description}>
          Vérifiez vos informations avant de continuer. Assurez-vous que vos expériences, formations, coordonnées
          et compétences sont correctes.
        </p>
      </div>

      {missing.length > 0 ? (
        <Alert variant="info">
          <ul className={styles.missingList}>
            {missing.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </Alert>
      ) : (
        <Alert variant="success">Toutes les informations essentielles sont renseignées.</Alert>
      )}

      <div className={styles.documentWrapper}>
        <CvDocument cv={cv} />
      </div>

      {onOpenAts ? (
        <button type="button" className={styles.atsLink} onClick={onOpenAts}>
          Analyser la compatibilité ATS (optionnel) →
        </button>
      ) : null}

      <div className={styles.actions}>
        <Button type="button" variant="secondary" onClick={onEdit} disabled={isConfirming}>
          Modifier mes informations
        </Button>
        <Button type="button" variant="secondary" onClick={handleDownloadPdf} disabled={isConfirming}>
          Télécharger en PDF
        </Button>
        <Button type="button" onClick={handleConfirm} isLoading={isConfirming}>
          Finaliser mon CV
        </Button>
      </div>
    </div>
  );
}
