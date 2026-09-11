import { memo } from "react";
import type { CvCertification } from "@/types/cv";
import { formatDateRange } from "./formatDateRange";
import { toHref } from "./previewLinks";
import shared from "./PreviewShared.module.css";

export const PreviewCertifications = memo(function PreviewCertifications({ items }: { items: CvCertification[] }) {
  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Certifications</h2>
      {/* `data-cv-columns="auto"` : opt-in au levier structurel du moteur
          une-page (CvDocument.module.css). Une certification tient sur une a
          deux lignes courtes - la passer sur deux colonnes quand le CV
          deborde recupere de la hauteur sans reduire ni espacements ni
          police. Sans depassement, l'attribut reste inerte : la section
          garde sa disposition pleine largeur. */}
      <div data-cv-columns="auto">
        {items.map((item) => (
          <article key={item.client_id} className={shared.entry}>
            <div className={shared.entryHeader}>
              <span className={shared.entryTitle}>
                {item.name}
                {item.issuer ? ` — ${item.issuer}` : ""}
              </span>
              <span className={shared.entryMeta}>
                {formatDateRange(
                  item.issue_date,
                  item.expiry_date,
                  false,
                  item.issue_date_precision,
                  item.expiry_date_precision
                )}
              </span>
            </div>
            {item.credential_id || item.url ? (
              <p className={shared.linkLine}>
                {item.credential_id ? `Identifiant : ${item.credential_id}` : null}
                {item.credential_id && item.url ? "  ·  " : null}
                {item.url ? (
                  <a href={toHref(item.url)} target="_blank" rel="noreferrer noopener">
                    Voir la certification ↗
                  </a>
                ) : null}
              </p>
            ) : null}
          </article>
        ))}
      </div>
    </section>
  );
});
