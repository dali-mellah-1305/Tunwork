import type { Cv } from "@/types/cv";
import type { PreviewHeaderData } from "../sections/PreviewHeader";

/** Contrat commun aux 3 layouts (executif, ATS, europass) : voir plan4.md §7. */
export interface CvLayoutProps {
  cv: Cv;
  headerData: PreviewHeaderData;
}
