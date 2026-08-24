"use client";

import { Suspense } from "react";
import { notFound, useParams } from "next/navigation";
import { CvEditorProvider } from "@/context/CvEditorContext";
import { CvEditorShell } from "@/components/cv-editor/CvEditorShell";

export default function CvEditorPage() {
  const params = useParams<{ cvId: string }>();
  const cvId = Number(params.cvId);

  if (!Number.isInteger(cvId) || cvId <= 0) {
    notFound();
  }

  return (
    <CvEditorProvider cvId={cvId}>
      <Suspense fallback={null}>
        <CvEditorShell />
      </Suspense>
    </CvEditorProvider>
  );
}
