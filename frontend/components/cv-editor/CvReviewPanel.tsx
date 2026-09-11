"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { CvDocument } from "@/components/cv-preview/CvDocument";
import { CvPreviewStage } from "@/components/cv-preview/CvPreviewStage";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvService } from "@/services/cv";
import { cvTemplatesService } from "@/services/cvTemplates";
import { ApiError } from "@/types";
import type { CvExportFormat } from "@/types/cv";
import { getMissingHighlights } from "@/utils/cvCompleteness";
import type { ImportFieldWarnings } from "@/utils/cvImportConfidence";
import styles from "./CvReviewPanel.module.css";

const EXPORT_FORMAT_LABELS: Record<CvExportFormat, string> = {
  pdf: "PDF",
  docx: "Word (.docx)",
  png: "Image (PNG)",
  jpeg: "Image (JPEG)",
};

interface CvReviewPanelProps {
  onEdit: () => void;
}

/**
 * Etape de verification finale, commune au parcours manuel et au parcours
 * import (les deux convergent vers le meme modele `Cv`, donc vers la meme
 * etape de revue) : reutilise `CvDocument` tel quel plutot que de reconstruire
 * un second rendu "resume de CV".
 *
 * C'est CE point qui garantit "aperçu final = CV telecharge" : la page
 * d'impression capturee par le navigateur headless
 * (app/cv/[id]/print, cv_export_service.py) rend exactement le meme
 * `CvDocument`, a partir du meme etat serveur. La mise en scene (feuille A4,
 * zoom, plein ecran) est deleguee a `CvPreviewStage`, purement visuelle :
 * elle n'altere ni la largeur du document, ni ses marges, ni son corps de
 * texte, donc jamais la fidelite a l'export.
 */
function countImportWarnings(warnings: ImportFieldWarnings | null): number {
  if (!warnings) return 0;
  return (
    warnings.personal.length +
    warnings.summaryFields.length +
    warnings.experiences.length +
    warnings.education.length +
    warnings.projects.length +
    warnings.certifications.length +
    warnings.languages.length
  );
}

export function CvReviewPanel({ onEdit }: CvReviewPanelProps) {
  const { cv, flushPending, importFieldWarnings, dismissImportFieldWarnings } = useCvEditor();
  const router = useRouter();
  const { showToast } = useToast();
  const [isConfirming, setIsConfirming] = useState(false);
  const [exportFormat, setExportFormat] = useState<CvExportFormat>("pdf");
  const [isExporting, setIsExporting] = useState(false);
  const [templateName, setTemplateName] = useState<string | null>(null);

  const templateId = cv?.template_id;

  useEffect(() => {
    if (!templateId) {
      setTemplateName(null);
      return;
    }
    let cancelled = false;
    cvTemplatesService
      .list(templateId)
      .then((templates) => {
        if (cancelled) return;
        setTemplateName(templates.find((template) => template.id === templateId)?.name ?? null);
      })
      .catch(() => {
        // Best effort : le nom du modele n'est qu'un rappel de confort, son
        // absence ne doit jamais bloquer l'aperçu final.
      });
    return () => {
      cancelled = true;
    };
  }, [templateId]);

  if (!cv) return null;

  const missing = getMissingHighlights(cv);
  const importWarningCount = countImportWarnings(importFieldWarnings);
  // Toujours vrai en pratique (template_id porte un defaut a la creation, cf
  // DEFAULT_TEMPLATE_ID) : garde defensive explicitement demandee par la
  // specification produit (plan4.md §9.1 / §20), pas un cas reellement
  // atteignable dans le parcours normal.
  const hasTemplate = Boolean(cv.template_id);

  async function handleDownload() {
    setIsExporting(true);
    try {
      // L'export est reconstruit cote serveur depuis le CV persiste : sans
      // ce flush, un telechargement lance pendant la fenetre de debounce
      // (900ms) recupererait une version anterieure aux dernieres saisies.
      const saved = await flushPending();
      if (!saved) {
        showToast("La sauvegarde de vos dernières modifications a échoué. Réessayez avant de télécharger.", "error");
        return;
      }
      const { blob, filename } = await cvService.exportCv(cv!.id, exportFormat);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "Échec du téléchargement.", "error");
    } finally {
      setIsExporting(false);
    }
  }

  async function handleConfirm() {
    setIsConfirming(true);
    try {
      // S'assure que les toutes dernieres modifications (pas encore
      // ecrites par le debounce naturel) sont bien persistees avant de
      // marquer le CV comme finalise.
      const saved = await flushPending();
      if (!saved) {
        showToast("La sauvegarde de vos dernières modifications a échoué. Réessayez.", "error");
        return;
      }
      // Ecriture immediate (pas via le canal debounce) : une confirmation
      // explicite doit etre enregistree avant de quitter la page.
      await cvService.update(cv!.id, { status: "completed" });
      dismissImportFieldWarnings();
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
          Voici votre CV tel qu&apos;il sera exporté. Vérifiez vos expériences, formations, coordonnées et
          compétences avant de le télécharger.
        </p>
      </div>

      {importWarningCount > 0 ? (
        <Alert variant="info">
          {importWarningCount} information{importWarningCount > 1 ? "s" : ""} extraite
          {importWarningCount > 1 ? "s" : ""} automatiquement de votre ancien CV{" "}
          {importWarningCount > 1 ? "restent" : "reste"} signalée{importWarningCount > 1 ? "s" : ""} par ⚠ dans les
          sections concernées — vérifiez-les avant de finaliser.
        </Alert>
      ) : null}

      {!hasTemplate ? (
        <Alert variant="error">Veuillez sélectionner un modèle de CV.</Alert>
      ) : missing.length > 0 ? (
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

      <CvPreviewStage
        allowFullscreen
        documentKey={cv.template_id}
        label={
          hasTemplate ? (
            <>
              <span className={styles.templateLabel}>Modèle</span>
              <strong className={styles.templateName}>{templateName ?? "…"}</strong>
              <button type="button" className={styles.templateChangeLink} onClick={onEdit}>
                Changer
              </button>
            </>
          ) : null
        }
      >
        <CvDocument cv={cv} />
      </CvPreviewStage>

      {/* Barre d'actions collante : le CV occupe toute la hauteur utile, les
          actions doivent rester atteignables sans revenir en bas de page. */}
      <div className={styles.actions}>
        <Button type="button" variant="secondary" onClick={onEdit} disabled={isConfirming}>
          Modifier mes informations
        </Button>
        <div className={styles.exportGroup}>
          <Select
            aria-label="Format de téléchargement"
            value={exportFormat}
            onChange={(event) => setExportFormat(event.target.value as CvExportFormat)}
            disabled={isExporting || !hasTemplate}
          >
            {Object.entries(EXPORT_FORMAT_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
          <Button type="button" variant="secondary" onClick={handleDownload} isLoading={isExporting} disabled={!hasTemplate}>
            Télécharger
          </Button>
        </div>
        <Button type="button" onClick={handleConfirm} isLoading={isConfirming} disabled={!hasTemplate}>
          Finaliser mon CV
        </Button>
      </div>
    </div>
  );
}
