"use client";

import { useEffect, useRef, useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { CvDocument } from "@/components/cv-preview/CvDocument";
import { CvPreviewStage } from "@/components/cv-preview/CvPreviewStage";
import { cvImproveService } from "@/services/cvImprove";
import { ApiError } from "@/types";
import type { Cv, DesignSettings } from "@/types/cv";
import styles from "./TemplatePreviewModal.module.css";

interface TemplatePreviewModalProps {
  cv: Cv;
  templateId: string | null;
  templateName?: string;
  /** Vrai quand le CV utilise deja ce modele : le bouton de confirmation le dit. */
  isSelected?: boolean;
  isApplying?: boolean;
  onSelect?: () => void;
  onClose: () => void;
}

/**
 * Aperçu REEL du modèle : le CV du candidat, rendu avec le gabarit ET
 * l'habillage du modèle choisi, sans rien enregistrer tant que
 * « Choisir ce modèle » n'est pas confirmé.
 *
 * Point corrigé ici : un modèle ne se résume pas à son composant de rendu.
 * Ce qui distingue « Europass Moderne » d'« Europass Classique » — bandeau,
 * couleurs, police, colonnes, frise — vit dans `design_settings`, appliqué
 * par le preset du modèle. Remplacer seulement `template_id` affichait donc
 * le bon gabarit avec l'ANCIEN habillage : les trois modèles d'une même
 * famille paraissaient identiques, et l'aperçu ne correspondait pas au CV
 * obtenu après sélection.
 *
 * Les réglages fusionnés sont calculés par le serveur
 * (`GET /cv/{id}/style/preview`), avec le même code que l'écriture : cet
 * aperçu montre exactement ce que produira la sélection, sans qu'un preset
 * ait à être dupliqué côté client.
 */
export function TemplatePreviewModal({
  cv,
  templateId,
  templateName,
  isSelected = false,
  isApplying = false,
  onSelect,
  onClose,
}: TemplatePreviewModalProps) {
  const [design, setDesign] = useState<DesignSettings | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Incremente par le bouton "Réessayer" : force une nouvelle tentative meme
  // quand `cv.id`/`templateId` n'ont pas change (voir plan_modelcv.md §9.1).
  // Un echec n'alimente jamais le cache (voir plus bas), donc rejouer cet
  // effet relance bien un appel reseau plutot que de reservir une ancienne
  // valeur.
  const [retryToken, setRetryToken] = useState(0);
  // Un modèle déjà prévisualisé ne redéclenche pas d'appel : aller-retour
  // entre deux modèles pour les comparer doit être instantané.
  const cacheRef = useRef<Map<string, DesignSettings>>(new Map());

  useEffect(() => {
    if (!templateId) return;

    const cached = cacheRef.current.get(templateId);
    if (cached) {
      setDesign(cached);
      setError(null);
      return;
    }

    let cancelled = false;
    setDesign(null);
    setError(null);

    cvImproveService
      .previewStyle(cv.id, templateId)
      .then((settings) => {
        cacheRef.current.set(templateId, settings);
        if (cancelled) return;
        setDesign(settings);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof ApiError ? err.message : "L'aperçu de ce modèle n'a pas pu être chargé.");
      });

    return () => {
      cancelled = true;
    };
  }, [cv.id, templateId, retryToken]);

  // Le cache est indexé par modèle mais dépend du CV : un changement de CV
  // (ou de ses réglages courants) doit le vider plutôt que resservir une
  // fusion calculée sur un autre état.
  useEffect(() => {
    cacheRef.current.clear();
  }, [cv.id, cv.design_settings]);

  return (
    <Modal
      isOpen={templateId !== null}
      onClose={onClose}
      title={templateName ? `Aperçu — ${templateName}` : "Aperçu du modèle"}
      size="xl"
      footer={
        onSelect ? (
          <>
            <Button type="button" variant="secondary" onClick={onClose}>
              Fermer
            </Button>
            <Button
              type="button"
              onClick={onSelect}
              isLoading={isApplying}
              disabled={isSelected || design === null}
              aria-pressed={isSelected}
            >
              {isSelected ? "Modèle actuel" : "Choisir ce modèle"}
            </Button>
          </>
        ) : undefined
      }
    >
      {templateId ? (
        <CvPreviewStage
          maxHeight="70vh"
          isLoading={design === null && error === null}
          error={error ? <Alert variant="error">{error}</Alert> : undefined}
          onRetry={error ? () => setRetryToken((token) => token + 1) : undefined}
          documentKey={templateId}
          label={
            <span className={styles.hint}>
              Votre CV, rendu avec ce modèle. Rien n&apos;est enregistré tant que vous ne l&apos;avez pas choisi.
            </span>
          }
        >
          {design ? <CvDocument cv={{ ...cv, template_id: templateId, design_settings: design }} /> : null}
        </CvPreviewStage>
      ) : null}
    </Modal>
  );
}
