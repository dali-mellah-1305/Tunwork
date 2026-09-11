import { memo } from "react";
import type { CvProject } from "@/types/cv";
import { formatDateRange } from "./formatDateRange";
import { toHref } from "./previewLinks";
import shared from "./PreviewShared.module.css";

export const PreviewProjects = memo(function PreviewProjects({ items }: { items: CvProject[] }) {
  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Projets</h2>
      {items.map((item) => (
        <article key={item.client_id} className={shared.entry}>
          <div className={shared.entryHeader}>
            <div className={shared.entryTitleBlock}>
              <span className={shared.entryTitle}>{item.name}</span>
              {item.role ? <span className={shared.entrySecondary}>{item.role}</span> : null}
            </div>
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
          {item.achievements && item.achievements.length > 0 ? (
            <ul className={shared.bulletList}>
              {item.achievements.map((achievement, index) => (
                <li key={index}>{achievement}</li>
              ))}
            </ul>
          ) : null}
          {/* Technologies (gauche) et liens (droite) sur UNE seule ligne au
              lieu de deux <p>/<div> distincts empiles : deux informations
              courtes et secondaires qui n'ont pas besoin chacune de leur
              propre ligne (plan_modelcv.md, "regrouper les technologies sur
              une ligne compacte", exploitation horizontale). */}
          {(item.technologies && item.technologies.length > 0) || item.url || item.repository_url ? (
            <div className={shared.metaRow}>
              {item.technologies && item.technologies.length > 0 ? (
                <div className={shared.tagRow}>
                  {item.technologies.map((tech, index) => (
                    <span key={index} className={shared.tag}>
                      {tech}
                    </span>
                  ))}
                </div>
              ) : (
                <span />
              )}
              {item.url || item.repository_url ? (
                <p className={shared.linkLine}>
                  {item.url ? (
                    <a href={toHref(item.url)} target="_blank" rel="noreferrer noopener">
                      Voir le projet ↗
                    </a>
                  ) : null}
                  {item.url && item.repository_url ? "  ·  " : null}
                  {item.repository_url ? (
                    <a href={toHref(item.repository_url)} target="_blank" rel="noreferrer noopener">
                      GitHub ↗
                    </a>
                  ) : null}
                </p>
              ) : null}
            </div>
          ) : null}
        </article>
      ))}
    </section>
  );
});
