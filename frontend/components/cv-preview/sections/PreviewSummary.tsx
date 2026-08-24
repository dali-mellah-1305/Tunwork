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
  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Profil</h2>
      {yearsExperience != null ? (
        <p className={shared.entrySubtitle}>{yearsExperience} année(s) d&rsquo;expérience</p>
      ) : null}
      {text ? <p className={shared.entryDescription}>{text}</p> : null}
      {objective ? <p className={shared.entryDescription}><strong>Objectif :</strong> {objective}</p> : null}
    </section>
  );
});
