import { memo } from "react";
import shared from "./PreviewShared.module.css";

interface PreviewSummaryProps {
  text?: string | null;
  objective?: string | null;
  yearsExperience?: number | null;
}

export const PreviewSummary = memo(function PreviewSummary({
  text,
  objective,
  yearsExperience,
}: PreviewSummaryProps) {
  // Mutuellement exclusifs (comme l'export DOCX, voir
  // cv_export_service.py::_write_summary) : `text` (le resume redige) prime
  // s'il existe. Les afficher empiles doublait la section - et surtout
  // dupliquait le mot "Objectif" avec le "Poste recherché" de l'en-tete, qui
  // decrit une donnee differente (`target_job_title`) - voir
  // PreviewHeader.tsx et plan_modelcv.md §6.
  const summaryText = text || objective;
  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Profil</h2>
      {yearsExperience != null ? (
        <p className={shared.entrySubtitle}>{yearsExperience} année(s) d&rsquo;expérience</p>
      ) : null}
      {summaryText ? <p className={shared.entryDescription}>{summaryText}</p> : null}
    </section>
  );
});
