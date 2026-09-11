import { memo } from "react";
import type { CvEducation } from "@/types/cv";
import { formatDateRange } from "./formatDateRange";
import shared from "./PreviewShared.module.css";

export const PreviewEducation = memo(function PreviewEducation({ items }: { items: CvEducation[] }) {
  // Opt-in au levier structurel du moteur une-page (voir
  // CvDocument.module.css) : une formation sans description tient sur deux a
  // trois lignes courtes, la passer sur deux colonnes quand le CV deborde
  // recupere de la hauteur sans reduire ni espacements ni police. Des qu'UNE
  // entree porte une description, la colonne etroite la rendrait etriquee :
  // la section reste alors pleine largeur - la densite suit le contenu reel,
  // elle n'est jamais imposee uniformement.
  const columnsFriendly = items.every((item) => !item.description);

  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Formation</h2>
      <div data-cv-columns={columnsFriendly ? "auto" : undefined}>
        {items.map((item) => (
          <article key={item.client_id} className={shared.entry}>
            <div className={shared.entryHeader}>
              <div className={shared.entryTitleBlock}>
                <span className={shared.entryTitle}>{item.degree}</span>
                {item.institution ? <span className={shared.entrySecondary}>{item.institution}</span> : null}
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
            {/* Une seule ligne, un seul <span> : deux <span> "entrySubtitle"
                adjacents (spec/mention d'un cote, ville/pays de l'autre) se
                collaient sans espace ni separateur - "...InformatiquesBientunis,
                Tunisie" sur le CV de reference (plan_modelcv.md §5). */}
            {item.field_of_study || item.honors || item.city || item.country ? (
              <span className={shared.entrySubtitle}>
                {[
                  [item.field_of_study, item.honors].filter(Boolean).join(" · "),
                  [item.city, item.country].filter(Boolean).join(", "),
                ]
                  .filter(Boolean)
                  .join(" — ")}
              </span>
            ) : null}
            {item.description ? <p className={shared.entryDescription}>{item.description}</p> : null}
            {item.projects && item.projects.length > 0 ? (
              <div className={shared.tagRow}>
                {item.projects.map((project, index) => (
                  <span key={index} className={shared.tag}>
                    {project}
                  </span>
                ))}
              </div>
            ) : null}
          </article>
        ))}
      </div>
    </section>
  );
});
