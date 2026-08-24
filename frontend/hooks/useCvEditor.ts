"use client";

import { useContext } from "react";
import { CvEditorContext, type CvEditorContextValue } from "@/context/CvEditorContext";

export function useCvEditor(): CvEditorContextValue {
  const context = useContext(CvEditorContext);
  if (!context) {
    throw new Error("useCvEditor doit etre utilise a l'interieur d'un CvEditorProvider.");
  }
  return context;
}
