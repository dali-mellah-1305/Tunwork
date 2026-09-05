"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

// La page d'impression (/cv/{id}/print) est chargee par un navigateur headless
// cote backend pour produire les exports PDF/PNG/JPEG (voir
// services/cv_export_service.py) : elle ne doit contenir que le CV, sans
// navigation ni pied de page, sous peine de les retrouver dans l'export.
const HIDDEN_CHROME_PATTERN = /^\/cv\/[^/]+\/print$/;

export function ChromeGate({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  if (pathname && HIDDEN_CHROME_PATTERN.test(pathname)) {
    return null;
  }
  return <>{children}</>;
}
