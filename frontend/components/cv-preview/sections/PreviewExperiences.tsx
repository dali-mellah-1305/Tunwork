import { memo } from "react";
import type { CvExperience } from "@/types/cv";
import { formatDateRange } from "./formatDateRange";
import shared from "./PreviewShared.module.css";

export const PreviewExperiences = memo(function PreviewExperiences({ items }: { items: CvExperience[] }) {
  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Expériences professionnelles</h2>
      {items.map((item) => (
        <article key={item.client_id} className={shared.entry}>
          <div className={shared.entryHeader}>
            <div className={shared.entryTitleBlock}>
              <span className={shared.entryTitle}>{item.job_title}</span>
              {item.company ? <span className={shared.entrySecondary}>{item.company}</span> : null}
            </div>
            <span className={shared.entryMeta}>
              {formatDateRange(
                item.start_date,
                item.end_date,
                item.is_current,
                item.start_date_precision,
                item.end_date_precision
              )}
            </span>
          </div>
          {item.city || item.country || item.contract_type ? (
            <span className={shared.entrySubtitle}>
              {[
                [item.city, item.country].filter(Boolean).join(", "),
                item.contract_type?.toUpperCase(),
              ].filter(Boolean).join(" · ")}
            </span>
          ) : null}
          {item.description ? <p className={shared.entryDescription}>{item.description}</p> : null}
          {/* Missions et realisations dans UNE seule liste (pas deux <ul>
              consecutives, chacune avec sa propre marge) : une economie de
              hauteur structurelle - le contenu (chaque puce) reste entier,
              seul le regroupement change (plan_modelcv.md, demande de
              reduire les repetitions de structure, pas le texte). */}
          {(item.missions && item.missions.length > 0) || (item.achievements && item.achievements.length > 0) ? (
            <ul className={shared.bulletList}>
              {(item.missions ?? []).map((mission, index) => (
                <li key={`mission-${index}`}>{mission}</li>
              ))}
              {(item.achievements ?? []).map((achievement, index) => (
                <li key={`achievement-${index}`}>{achievement}</li>
              ))}
            </ul>
          ) : null}
          {item.technologies && item.technologies.length > 0 ? (
            <div className={shared.tagRow}>
              {item.technologies.map((tech, index) => (
                <span key={index} className={shared.tag}>
                  {tech}
                </span>
              ))}
            </div>
          ) : null}
        </article>
      ))}
    </section>
  );
});
