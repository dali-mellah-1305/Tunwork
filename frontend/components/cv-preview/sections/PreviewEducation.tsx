import { memo } from "react";
import type { CvEducation } from "@/types/cv";
import { formatDateRange } from "./formatDateRange";
import shared from "./PreviewShared.module.css";

export const PreviewEducation = memo(function PreviewEducation({ items }: { items: CvEducation[] }) {
  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Formation</h2>
      {items.map((item) => (
        <article key={item.client_id} className={shared.entry}>
          <div className={shared.entryHeader}>
            <span className={shared.entryTitle}>
              {item.degree}
              {item.institution ? ` — ${item.institution}` : ""}
            </span>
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
          {item.field_of_study || item.honors ? (
            <span className={shared.entrySubtitle}>{[item.field_of_study, item.honors].filter(Boolean).join(" · ")}</span>
          ) : null}
          {item.city || item.country ? (
            <span className={shared.entrySubtitle}>{[item.city, item.country].filter(Boolean).join(", ")}</span>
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
    </section>
  );
});
