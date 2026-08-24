"use client";

import { useContext } from "react";
import { ToastContext, type ToastContextValue } from "@/context/ToastContext";

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error("useToast doit etre utilise a l'interieur d'un ToastProvider.");
  }
  return context;
}
