import { memo } from "react";
import type { CvProject } from "@/types/cv";
import { formatDateRange } from "./formatDateRange";
import shared from "./PreviewShared.module.css";

export const PreviewProjects = memo(function PreviewProjects({ items }: { items: CvProject[] }) {
  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Projets</h2>
      {items.map((item) => (
        <article key={item.client_id} className={shared.entry}>
          <div className={shared.entryHeader}>
            <span className={shared.entryTitle}>
              {item.name}
              {item.role ? ` — ${item.role}` : ""}
            </span>
            <span className={shared.entryMeta}>
              {formatDateRange(
                item.start_date,
                item.end_date,
                false,
                item.start_date_precision,
                item.end_date_precision
              )}
            </span>
          </div>
          {item.description ? <p className={shared.entryDescription}>{item.description}</p> : null}
          {item.url || item.repository_url ? (
            <p className={shared.linkLine}>
              {[item.url, item.repository_url].filter(Boolean).join(" · ")}
            </p>
          ) : null}
          {item.achievements && item.achievements.length > 0 ? (
            <ul className={shared.bulletList}>
              {item.achievements.map((achievement, index) => (
                <li key={index}>{achievement}</li>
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
