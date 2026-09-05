"use client";

import { notFound, useParams } from "next/navigation";
import { CvEditorProvider } from "@/context/CvEditorContext";
import { useCvEditor } from "@/hooks/useCvEditor";
import { CvDocument } from "@/components/cv-preview/CvDocument";

/**
 * Page volontairement minimale (aucun chrome d'edition) : c'est la page
 * qu'un navigateur headless charge cote backend pour produire les exports
 * PDF/PNG/JPEG (voir services/cv_export_service.py). Reutilise `CvDocument`
 * tel quel pour garantir que l'export correspond exactement a l'apercu
 * affiche dans l'editeur.
 */
function PrintDocument() {
  const { cv } = useCvEditor();
  if (!cv) return null;
  return <CvDocument cv={cv} />;
}

export default function CvPrintPage() {
  const params = useParams<{ id: string }>();
  const cvId = Number(params.id);

  if (!Number.isInteger(cvId) || cvId <= 0) {
    notFound();
  }

  return (
    <CvEditorProvider cvId={cvId}>
      <PrintDocument />
    </CvEditorProvider>
  );
}
