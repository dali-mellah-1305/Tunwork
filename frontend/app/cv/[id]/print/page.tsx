"use client";

import { Suspense } from "react";
import { notFound, useParams, useSearchParams } from "next/navigation";
import { CvEditorProvider } from "@/context/CvEditorContext";
import { useCvEditor } from "@/hooks/useCvEditor";
import { CvDocument } from "@/components/cv-preview/CvDocument";
import { parseFitPass } from "@/components/cv-preview/fitLadder";

/**
 * Page volontairement minimale (aucun chrome d'edition) : c'est la page
 * qu'un navigateur headless charge cote backend pour produire les exports
 * PDF/PNG/JPEG (voir services/cv_export_service.py). Reutilise `CvDocument`
 * tel quel pour garantir que l'export correspond exactement a l'apercu
 * affiche dans l'editeur.
 *
 * `?fitPass=N` : passe de rattrapage du moteur une-page. Le backend valide le
 * fichier REELLEMENT produit (nombre de pages du PDF) et, s'il depasse une
 * page, recharge cette meme page avec un `fitPass` incremente - qui relache
 * les planchers de l'echelle d'optimisation (voir fitLadder.ts).
 */
function PrintDocument() {
  const { cv } = useCvEditor();
  const searchParams = useSearchParams();
  if (!cv) return null;
  return <CvDocument cv={cv} fitPass={parseFitPass(searchParams.get("fitPass"))} />;
}

export default function CvPrintPage() {
  const params = useParams<{ id: string }>();
  const cvId = Number(params.id);

  if (!Number.isInteger(cvId) || cvId <= 0) {
    notFound();
  }

  return (
    <CvEditorProvider cvId={cvId}>
      {/* `useSearchParams` impose une frontiere Suspense en rendu statique
          (Next.js App Router) : sans elle, le build echoue sur cette page. */}
      <Suspense fallback={null}>
        <PrintDocument />
      </Suspense>
    </CvEditorProvider>
  );
}
