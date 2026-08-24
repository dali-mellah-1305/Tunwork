"use client";

import { forwardRef, useMemo, type ReactNode } from "react";
import type { Cv, CvSectionKey } from "@/types/cv";
import { PreviewHeader, type PreviewHeaderData } from "./sections/PreviewHeader";
import { PreviewSummary } from "./sections/PreviewSummary";
import { PreviewExperiences } from "./sections/PreviewExperiences";
import { PreviewEducation } from "./sections/PreviewEducation";
import { PreviewSkills } from "./sections/PreviewSkills";
import { PreviewLanguages } from "./sections/PreviewLanguages";
import { PreviewCertifications } from "./sections/PreviewCertifications";
import { PreviewProjects } from "./sections/PreviewProjects";
import { PreviewCustomSections } from "./sections/PreviewCustomSections";
import styles from "./CvDocument.module.css";

function renderSection(key: CvSectionKey, cv: Cv): ReactNode {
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

interface CvDocumentProps {
  cv: Cv;
}

/**
 * Document A4 rendu en flux continu (pas de decoupage DOM par page - trop
 * complexe pour la valeur ajoutee, cf decision d'architecture). Les lignes
 * de repere de page sont dessinees en arriere-plan tous les 297mm, et
 * `break-inside: avoid` sur chaque section/entree evite les coupures
 * disgracieuses aussi bien a l'ecran qu'a l'impression reelle.
 */
export const CvDocument = forwardRef<HTMLDivElement, CvDocumentProps>(function CvDocument({ cv }, ref) {
  const headerData: PreviewHeaderData = useMemo(
    () => ({
      first_name: cv.first_name,
      last_name: cv.last_name,
      headline: cv.headline,
      photo_url: cv.photo_url,
      email: cv.email,
      phone: cv.phone,
      address: cv.address,
      city: cv.city,
      postal_code: cv.postal_code,
      region: cv.region,
      country: cv.country,
      birth_date: cv.birth_date,
      age: cv.age,
      driving_license: cv.driving_license,
      nationality: cv.nationality,
      visible_optional_fields: cv.visible_optional_fields,
      target_job_title: cv.target_job_title,
      website_url: cv.website_url,
      portfolio_url: cv.portfolio_url,
      linkedin_url: cv.linkedin_url,
      github_url: cv.github_url,
      other_links: cv.other_links,
    }),
    [
      cv.first_name,
      cv.last_name,
      cv.headline,
      cv.photo_url,
      cv.email,
      cv.phone,
      cv.address,
      cv.city,
      cv.postal_code,
      cv.region,
      cv.country,
      cv.birth_date,
      cv.age,
      cv.driving_license,
      cv.nationality,
      cv.visible_optional_fields,
      cv.target_job_title,
      cv.website_url,
      cv.portfolio_url,
      cv.linkedin_url,
      cv.github_url,
      cv.other_links,
    ]
  );

  const documentStyle = {
    "--cv-primary-color": cv.design_settings.primary_color || "var(--color-accent-strong)",
    "--cv-font-size-scale": cv.design_settings.font_size === "sm" ? "0.93" : cv.design_settings.font_size === "lg" ? "1.08" : "1",
    "--cv-density-gap": cv.design_settings.density === "compact" ? "12px" : cv.design_settings.density === "spacious" ? "26px" : "18px",
  } as React.CSSProperties;

  const orderedKeys = cv.sections_order.filter((key) => !cv.hidden_sections.includes(key));

  return (
    <div ref={ref} id="cv-print-root" className={styles.page} style={documentStyle}>
      <PreviewHeader data={headerData} />
      {orderedKeys.map((key) => renderSection(key, cv))}
    </div>
  );
});
