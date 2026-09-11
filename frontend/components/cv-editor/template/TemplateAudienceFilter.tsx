"use client";

import type { TemplateAudienceGroup } from "@/types/cvTemplate";
import styles from "./TemplateAudienceFilter.module.css";

interface TemplateAudienceFilterProps {
  groups: TemplateAudienceGroup[];
  /** `null` = aucune catégorie choisie : toute la bibliothèque est affichée. */
  value: string | null;
  onChange: (groupId: string | null) => void;
  /** Nombre de modèles par catégorie, pour annoncer le résultat avant le clic. */
  countByGroup: Record<string, number>;
  totalCount: number;
}

/**
 * Filtre principal de la bibliothèque : pour QUI ce CV est-il rédigé.
 *
 * Le filtrage s'appuie sur `CvTemplate.audience_groups`, une donnée du
 * catalogue serveur — jamais sur le nom ni sur la famille du modèle. Les
 * catégories elles-mêmes viennent de l'API : en ajouter une troisième ne
 * demande aucune modification ici.
 */
export function TemplateAudienceFilter({
  groups,
  value,
  onChange,
  countByGroup,
  totalCount,
}: TemplateAudienceFilterProps) {
  return (
    <section className={styles.root} aria-labelledby="template-audience-question">
      <h3 id="template-audience-question" className={styles.question}>
        Pour quel type de profil créez-vous ce CV&nbsp;?
      </h3>

      <div className={styles.options} role="group" aria-labelledby="template-audience-question">
        {groups.map((group) => {
          const isActive = value === group.id;
          const count = countByGroup[group.id] ?? 0;
          return (
            <button
              key={group.id}
              type="button"
              className={[styles.option, isActive ? styles.optionActive : ""].filter(Boolean).join(" ")}
              aria-pressed={isActive}
              data-testid={`audience-group-${group.id}`}
              // Re-cliquer le groupe actif le CONSERVE (voir plan_modelcv.md
              // §6.3) : seul "Voir tous les modeles" reinitialise, pour eviter
              // une desactivation accidentelle sur un second clic.
              onClick={() => onChange(group.id)}
            >
              <span className={styles.optionHead}>
                <span className={styles.optionLabel}>{group.label}</span>
                <span className={styles.optionCount}>
                  {count} modèle{count > 1 ? "s" : ""}
                </span>
              </span>
              <span className={styles.optionDescription}>{group.description}</span>
              {isActive ? (
                <span className={styles.check} aria-hidden="true">
                  ✓
                </span>
              ) : null}
            </button>
          );
        })}
      </div>

      <button
        type="button"
        className={[styles.reset, value === null ? styles.resetActive : ""].filter(Boolean).join(" ")}
        aria-pressed={value === null}
        onClick={() => onChange(null)}
      >
        Voir tous les modèles ({totalCount})
      </button>
    </section>
  );
}
