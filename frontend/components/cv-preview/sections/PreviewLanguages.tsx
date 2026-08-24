import { memo } from "react";
import type { CvLanguage } from "@/types/cv";
import shared from "./PreviewShared.module.css";

export const PreviewLanguages = memo(function PreviewLanguages({ items }: { items: CvLanguage[] }) {
  return (
    <section className={shared.section}>
      <h2 className={shared.sectionLabel}>Langues</h2>
      <div className={shared.tagRow}>
        {items.map((item) => (
          <span key={item.client_id} className={shared.tag}>
            {item.name}{item.level ? ` · ${item.level}` : ""}
          </span>
        ))}
      </div>
    </section>
  );
});
