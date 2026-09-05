import type { ReactNode } from "react";
import type { Cv, CvSectionKey } from "@/types/cv";
import { PreviewCertifications } from "../sections/PreviewCertifications";
import { PreviewCustomSections } from "../sections/PreviewCustomSections";
import { PreviewEducation } from "../sections/PreviewEducation";
import { PreviewExperiences } from "../sections/PreviewExperiences";
import { PreviewLanguages } from "../sections/PreviewLanguages";
import { PreviewProjects } from "../sections/PreviewProjects";
import { PreviewSkills } from "../sections/PreviewSkills";
import { PreviewSummary } from "../sections/PreviewSummary";

/**
 * Rendu d'une section de contenu a partir de sa cle. Seul point de
 * l'application qui associe une cle de section a son composant `Preview*`
 * (D7/D6 de plan4.md) - partage par les 3 layouts, pour qu'un correctif ici
 * profite aux 9 modeles sans duplication.
 */
export function renderCvSection(key: CvSectionKey, cv: Cv): ReactNode {
  switch (key) {
    case "summary":
      return cv.professional_summary || cv.professional_objective || cv.years_experience != null ? (
        <PreviewSummary
          key={key}
          text={cv.professional_summary}
          objective={cv.professional_objective}
          yearsExperience={cv.years_experience}
        />
      ) : null;
    case "experiences":
      return cv.experiences.length > 0 ? <PreviewExperiences key={key} items={cv.experiences} /> : null;
    case "education":
      return cv.education_entries.length > 0 ? <PreviewEducation key={key} items={cv.education_entries} /> : null;
    case "skills":
      return cv.skills.length > 0 ? <PreviewSkills key={key} items={cv.skills} /> : null;
    case "languages":
      return cv.languages.length > 0 ? <PreviewLanguages key={key} items={cv.languages} /> : null;
    case "certifications":
      return cv.certifications.length > 0 ? <PreviewCertifications key={key} items={cv.certifications} /> : null;
    case "projects":
      return cv.projects.length > 0 ? <PreviewProjects key={key} items={cv.projects} /> : null;
    case "custom":
      return <PreviewCustomSections key={key} sections={cv.custom_sections} />;
    default:
      return null;
  }
}

/** Sections visibles dans l'ordre choisi par le candidat (`sections_order` moins `hidden_sections`). */
export function visibleSectionOrder(cv: Cv): CvSectionKey[] {
  return cv.sections_order.filter((key) => !cv.hidden_sections.includes(key));
}
