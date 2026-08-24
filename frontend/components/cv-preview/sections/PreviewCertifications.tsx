import { memo } from "react";
import type { CvCertification } from "@/types/cv";
import { formatDateRange } from "./formatDateRange";
import shared from "./PreviewShared.module.css";

export const PreviewCertifications = memo(function PreviewCertifications({ items }: { items: CvCertification[] }) {
  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Certifications</h2>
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
              {[item.credential_id ? `Identifiant : ${item.credential_id}` : null, item.url].filter(Boolean).join(" · ")}
            </p>
          ) : null}
        </article>
      ))}
    </section>
  );
});
