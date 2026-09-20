import type { ComponentType } from "react";
import type { TemplateRendererKey } from "@/types/cvTemplate";
import { CaviLayout } from "./CaviLayout";
import { AtsLayout } from "./AtsLayout";
import { EuropassLayout } from "./EuropassLayout";
import { ExecutiveLayout } from "./ExecutiveLayout";
import { resolveRenderer } from "./templateRenderer";
import type { CvLayoutProps } from "./types";

/** Point de dispatch unique modele -> composant de rendu (D6 de plan4.md). */
export const TEMPLATE_LAYOUTS: Record<TemplateRendererKey, ComponentType<CvLayoutProps>> = {
  cavi: CaviLayout,
  executive: ExecutiveLayout,
  ats: AtsLayout,
  europass: EuropassLayout,
};

export { resolveRenderer };
export type { CvLayoutProps };
