"use client";

import { CvDocument } from "@/components/cv-preview/CvDocument";
import { Modal } from "@/components/ui/Modal";
import type { Cv } from "@/types/cv";
import styles from "./TemplatePreviewModal.module.css";

interface TemplatePreviewModalProps {
  cv: Cv;
  templateId: string | null;
  templateName?: string;
  onClose: () => void;
}

/**
 * Apercu REEL (pas seulement une vignette) : rend le CV courant du candidat
 * avec le modele choisi pour l'apercu, sans rien enregistrer tant que
 * "Sélectionner" n'est pas confirme - voir plan4.md §9.
 */
export function TemplatePreviewModal({ cv, templateId, templateName, onClose }: TemplatePreviewModalProps) {
  return (
    <Modal
      isOpen={templateId !== null}
      onClose={onClose}
      title={templateName ? `Aperçu — ${templateName}` : "Aperçu du modèle"}
      size="lg"
    >
      {templateId ? (
        <div className={styles.stage}>
          <div className={styles.scaler}>
            <CvDocument cv={{ ...cv, template_id: templateId }} />
          </div>
        </div>
      ) : null}
    </Modal>
  );
}
