"use client";

import { Button } from "@/components/ui/Button";
import type { CvTemplate } from "@/types/cvTemplate";
import { TemplateThumb } from "./TemplateThumb";
import styles from "./TemplateCard.module.css";

const ATS_LABEL: Record<CvTemplate["ats_level"], string> = {
  safe: "Optimisé ATS",
  ok: "Compatible ATS",
  risk: "Priorité au design",
};

// Au-dela, la ligne "profils recommandes" passe sur deux lignes et deforme la
// grille : les publics suivants restent lisibles au survol.
const MAX_VISIBLE_AUDIENCES = 3;

interface TemplateCardProps {
  template: CvTemplate;
  isSelected: boolean;
  isRecommended: boolean;
  recommendationReason?: string;
  isApplying: boolean;
  onSelect: () => void;
  onPreview: () => void;
}

/**
 * Carte d'un modele de la bibliotheque (etape "Choisir le modele de CV").
 * Le modele desactive par un administrateur (mais deja choisi par ce CV)
 * reste affiche, non re-selectionnable - voir plan4.md §9.2.
 */
export function TemplateCard({
  template,
  isSelected,
  isRecommended,
  recommendationReason,
  isApplying,
  onSelect,
  onPreview,
}: TemplateCardProps) {
  const cardClassName = [styles.card, isSelected ? styles.selected : "", !template.active ? styles.inactive : ""]
    .filter(Boolean)
    .join(" ");

  const visibleAudiences = template.audience_labels.slice(0, MAX_VISIBLE_AUDIENCES);
  const hiddenCount = template.audience_labels.length - visibleAudiences.length;

  return (
    <div className={cardClassName} data-testid={`template-card-${template.id}`}>
      {isRecommended ? (
        <span className={styles.recommended} title={recommendationReason}>
          Recommandé pour ce candidat
        </span>
      ) : null}
      {isSelected ? <span className={styles.selectedBadge}>✓ Modèle sélectionné</span> : null}

      <div className={styles.thumbWrap}>
        <TemplateThumb template={template} />
      </div>

      <div className={styles.body}>
        <div>
          <div className={styles.name}>{template.name}</div>
          <div className={styles.family}>{template.family_label}</div>
        </div>

        <p className={styles.description}>{template.description}</p>

        {/* Profils recommandes : la reponse a "est-ce un modele pour moi ?",
            donnee avant les caracteristiques techniques du modele. Absents
            d'un catalogue anterieur a la classification par public, auquel
            cas la carte se lit sans eux plutot que d'afficher une ligne vide. */}
        {visibleAudiences.length > 0 ? (
          <p className={styles.audiences} title={template.audience_labels.join(" • ")}>
            {visibleAudiences.join(" • ")}
            {hiddenCount > 0 ? ` +${hiddenCount}` : ""}
          </p>
        ) : null}

        <div className={styles.badges}>
          <span className={[styles.badge, template.ats_level !== "risk" ? styles.badgeAts : ""].join(" ")}>
            {ATS_LABEL[template.ats_level]}
          </span>
          <span className={styles.badge}>{template.photo_allowed ? "Photo possible" : "Sans photo"}</span>
          <span className={styles.badge}>
            {template.columns} colonne{template.columns > 1 ? "s" : ""}
          </span>
        </div>

        <p className={styles.markets}>{template.target_markets.join(" / ")}</p>

        {!template.active ? <p className={styles.inactiveNotice}>Modèle retiré du catalogue</p> : null}

        <div className={styles.actions}>
          <Button
            type="button"
            variant="secondary"
            small
            onClick={onPreview}
            aria-label={`Aperçu du modèle ${template.name}`}
          >
            Aperçu
          </Button>
          <Button
            type="button"
            variant={isSelected ? "secondary" : "primary"}
            small
            isLoading={isApplying}
            disabled={!template.active && !isSelected}
            aria-pressed={isSelected}
            aria-label={isSelected ? `${template.name} est le modèle sélectionné` : `Choisir le modèle ${template.name}`}
            onClick={onSelect}
          >
            {isSelected ? "Sélectionné" : "Choisir"}
          </Button>
        </div>
      </div>
    </div>
  );
}
