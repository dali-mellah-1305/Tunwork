import { memo } from "react";
import type { CvCustomSection } from "@/types/cv";
import { isTagOnlyKind } from "@/components/cv-editor/sections/customSectionKinds";
import { formatDateRange } from "./formatDateRange";
import { toHref } from "./previewLinks";
import shared from "./PreviewShared.module.css";

export const PreviewCustomSections = memo(function PreviewCustomSections({
  sections,
}: {
  sections: CvCustomSection[];
}) {
  const visible = sections.filter((section) => section.is_visible && section.entries.length > 0);
  if (visible.length === 0) return null;

  return (
    <>
      {visible.map((section) => (
        <section key={section.client_id} className={shared.section}>
          <h2 className={shared.sectionLabel}>{section.title}</h2>
          {isTagOnlyKind(section.kind) ? (
            <div className={shared.tagRow}>
              {section.entries.map((entry) => (
                <span key={entry.client_id} className={shared.tag}>
                  {entry.title}{entry.description ? ` — ${entry.description}` : ""}
                </span>
              ))}
            </div>
          ) : (
            section.entries.map((entry) => (
              <article key={entry.client_id} className={shared.entry}>
                <div className={shared.entryHeader}>
                  <div className={shared.entryTitleBlock}>
                    <span className={shared.entryTitle}>{entry.title}</span>
                    {entry.organization ? <span className={shared.entrySecondary}>{entry.organization}</span> : null}
                  </div>
                  <span className={shared.entryMeta}>{formatDateRange(entry.start_date, entry.end_date)}</span>
                </div>
                {/* Un seul <span> : deux adjacents se collaient sans
                    separateur, meme defaut que PreviewEducation.tsx
                    (plan_modelcv.md §5). */}
                {entry.subtitle || entry.location ? (
                  <span className={shared.entrySubtitle}>
                    {[entry.subtitle, entry.location].filter(Boolean).join(" — ")}
                  </span>
                ) : null}
                {entry.description ? <p className={shared.entryDescription}>{entry.description}</p> : null}
                {entry.url ? (
                  <p className={shared.linkLine}>
                    <a href={toHref(entry.url)} target="_blank" rel="noreferrer noopener">
                      Voir ↗
                    </a>
                  </p>
                ) : null}
                {entry.extra && Object.keys(entry.extra).length > 0 ? (
                  <p className={shared.extraLine}>
                    {Object.entries(entry.extra)
                      .map(([label, value]) => `${label} : ${String(value)}`)
                      .join(" · ")}
                  </p>
                ) : null}
              </article>
            ))
          )}
        </section>
      ))}
    </>
  );
});
