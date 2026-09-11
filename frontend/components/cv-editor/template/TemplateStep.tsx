"use client";

import { useEffect, useMemo, useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Skeleton } from "@/components/ui/Skeleton";
import { Tabs } from "@/components/ui/Tabs";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvTemplatesService } from "@/services/cvTemplates";
import { ApiError } from "@/types";
import type { CvTemplate, TemplateAudienceGroup, TemplateRecommendation } from "@/types/cvTemplate";
import { TemplateAudienceFilter } from "./TemplateAudienceFilter";
import { TemplateCard } from "./TemplateCard";
import { TemplateComparison } from "./TemplateComparison";
import { TemplateFilters, type TemplateFilterState } from "./TemplateFilters";
import { TemplatePreviewModal } from "./TemplatePreviewModal";
import styles from "./TemplateStep.module.css";

const TABS = [
  { value: "library", label: "Bibliothèque" },
  { value: "compare", label: "Comparer les modèles" },
];

// Filtres secondaires masques en-deca de ce nombre de modeles visibles, pour
// ne pas surcharger l'interface d'une petite bibliotheque (voir plan4.md §17).
const FILTERS_MIN_TEMPLATES = 6;

const SKELETON_CARDS = 6;

const DEFAULT_FILTERS: TemplateFilterState = { family: "all", atsOnly: false, noPhotoOnly: false, market: "all" };

/**
 * Etape "Choisir le modèle de CV" du parcours guide, inseree juste avant
 * l'apercu final (voir plan4.md §6). Le choix s'ecrit via `applyStyle`
 * (memes canal et versionnement que le panneau Design) : changer de modele
 * n'affecte jamais les donnees du CV, seulement sa presentation.
 *
 * Deux niveaux de filtrage, du plus parlant au plus technique :
 * la CATEGORIE DE PROFIL (pour qui ce CV est-il rédigé) d'abord, les filtres
 * de gabarit (famille, ATS, photo, marche) ensuite. Le premier s'appuie sur
 * `template.audience_groups`, une donnee du catalogue serveur - jamais sur le
 * nom du modele. Tout se fait en memoire : aucun rechargement, aucun appel
 * reseau au changement de categorie.
 */
export function TemplateStep() {
  const { cv, applyStyle } = useCvEditor();
  const { showToast } = useToast();

  const [templates, setTemplates] = useState<CvTemplate[] | null>(null);
  const [audienceGroups, setAudienceGroups] = useState<TemplateAudienceGroup[]>([]);
  const [recommendation, setRecommendation] = useState<TemplateRecommendation | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<string>("library");
  const [audienceGroupId, setAudienceGroupId] = useState<string | null>(null);
  const [filters, setFilters] = useState<TemplateFilterState>(DEFAULT_FILTERS);
  const [applyingId, setApplyingId] = useState<string | null>(null);
  const [previewId, setPreviewId] = useState<string | null>(null);

  useEffect(() => {
    if (!cv) return;
    let cancelled = false;

    Promise.all([
      cvTemplatesService.list(cv.template_id),
      // Aide de confort, jamais une condition d'affichage de la bibliotheque
      // (voir plan_modelcv.md M09) : une recommandation en erreur (5xx,
      // reseau) ne doit pas empecher de choisir un modele qui, lui, a bien
      // charge.
      cvTemplatesService.recommendation(cv.id).catch(() => null as TemplateRecommendation | null),
      // Meme raisonnement : sans categories, la bibliotheque reste utilisable
      // avec les filtres de gabarit - choisir un modele ne depend jamais d'elles.
      cvTemplatesService.audienceGroups().catch(() => [] as TemplateAudienceGroup[]),
    ])
      .then(([templateList, reco, groups]) => {
        if (cancelled) return;
        setTemplates(templateList);
        setRecommendation(reco);
        setAudienceGroups(groups);
      })
      .catch((error) => {
        if (cancelled) return;
        setLoadError(
          error instanceof ApiError ? error.message : "Impossible de charger la bibliothèque de modèles."
        );
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cv?.id]);

  const markets = useMemo(() => {
    if (!templates) return [];
    const set = new Set<string>();
    for (const template of templates) {
      for (const market of template.target_markets) set.add(market);
    }
    return Array.from(set).sort();
  }, [templates]);

  // Compte par categorie : affiche sur les boutons pour annoncer le resultat
  // du filtre AVANT le clic.
  const countByGroup = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const group of audienceGroups) {
      counts[group.id] = templates?.filter((t) => t.audience_groups.includes(group.id)).length ?? 0;
    }
    return counts;
  }, [templates, audienceGroups]);

  const filteredTemplates = useMemo(() => {
    if (!templates) return [];
    return templates.filter((template) => {
      if (audienceGroupId && !template.audience_groups.includes(audienceGroupId)) return false;
      if (filters.family !== "all" && template.family !== filters.family) return false;
      if (filters.atsOnly && template.ats_level !== "safe") return false;
      if (filters.noPhotoOnly && template.photo_allowed) return false;
      if (filters.market !== "all" && !template.target_markets.includes(filters.market)) return false;
      return true;
    });
  }, [templates, audienceGroupId, filters]);

  async function handleSelect(template: CvTemplate) {
    if (!cv || applyingId) return;
    setApplyingId(template.id);
    try {
      await applyStyle({ template_id: template.id, label: `Modèle : ${template.name}` });
      setPreviewId(null);
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "Le modèle n'a pas pu être appliqué.", "error");
    } finally {
      setApplyingId(null);
    }
  }

  function resetFilters() {
    setAudienceGroupId(null);
    setFilters(DEFAULT_FILTERS);
  }

  if (!cv) return null;

  if (loadError) {
    return <Alert variant="error">{loadError}</Alert>;
  }

  const activeGroup = audienceGroups.find((group) => group.id === audienceGroupId) ?? null;
  const previewTemplate = templates?.find((template) => template.id === previewId) ?? null;
  // Le modele en cours d'utilisation peut sortir de la selection courante :
  // le signaler explicitement evite de croire qu'il a ete perdu.
  const selectedIsHidden =
    templates !== null && !filteredTemplates.some((template) => template.id === cv.template_id);
  const selectedTemplate = templates?.find((template) => template.id === cv.template_id) ?? null;

  return (
    <div className={styles.root}>
      <div className={styles.header}>
        <h2 className={styles.title}>Modèle de CV</h2>
        <p className={styles.description}>
          Le modèle définit la présentation de votre CV (mise en page, couleurs). Vos informations restent
          identiques quel que soit le modèle choisi, et vous pourrez en changer à tout moment sans rien perdre.
        </p>
      </div>

      <Tabs options={TABS} value={activeTab} onChange={setActiveTab} />

      {activeTab === "compare" ? (
        <div className={styles.section}>
          <TemplateComparison />
        </div>
      ) : (
        <div className={styles.section}>
          {templates === null ? (
            <div className={styles.skeletonGrid} role="status" aria-label="Chargement des modèles">
              {Array.from({ length: SKELETON_CARDS }, (_, index) => (
                <div key={index} className={styles.skeletonCard}>
                  <Skeleton height={150} radius="md" />
                  <Skeleton height={14} width="70%" />
                  <Skeleton height={12} width="45%" />
                  <Skeleton height={30} radius="md" />
                </div>
              ))}
            </div>
          ) : (
            <>
              {audienceGroups.length > 0 ? (
                <TemplateAudienceFilter
                  groups={audienceGroups}
                  value={audienceGroupId}
                  onChange={setAudienceGroupId}
                  countByGroup={countByGroup}
                  totalCount={templates.length}
                />
              ) : null}

              <div className={styles.resultsHeader}>
                <h3 className={styles.resultsTitle}>
                  {activeGroup ? (
                    <>
                      {/* "Adaptés à" plutôt que "Recommandés pour" : ceci reste
                          un filtre choisi par le candidat, pas un classement
                          calculé pour lui (voir plan_modelcv.md §4.3). */}
                      Modèles adaptés à&nbsp;:{" "}
                      <span className={styles.resultsGroup} data-testid="results-group">
                        {activeGroup.label}
                      </span>
                    </>
                  ) : (
                    "Tous les modèles"
                  )}
                </h3>
                <span className={styles.resultsCount} aria-live="polite">
                  {filteredTemplates.length} modèle{filteredTemplates.length > 1 ? "s" : ""}
                </span>
              </div>

              {templates.length > FILTERS_MIN_TEMPLATES ? (
                <TemplateFilters value={filters} onChange={setFilters} markets={markets} />
              ) : null}

              {selectedIsHidden && selectedTemplate ? (
                <p className={styles.hiddenSelection}>
                  Votre modèle actuel, <strong>{selectedTemplate.name}</strong>, ne fait pas partie de cette
                  sélection. Il reste appliqué à votre CV.
                  <button type="button" className={styles.hiddenSelectionLink} onClick={resetFilters}>
                    Afficher tous les modèles
                  </button>
                </p>
              ) : null}

              {filteredTemplates.length === 0 ? (
                <div className={styles.emptyState}>
                  <Alert variant="info">
                    Aucun modèle ne correspond à cette sélection. Élargissez la catégorie ou réinitialisez les
                    filtres.
                  </Alert>
                  <button type="button" className={styles.emptyStateButton} onClick={resetFilters}>
                    Réinitialiser les filtres
                  </button>
                </div>
              ) : (
                <div className={styles.grid} key={audienceGroupId ?? "all"}>
                  {filteredTemplates.map((template) => (
                    <TemplateCard
                      key={template.id}
                      template={template}
                      isSelected={template.id === cv.template_id}
                      isRecommended={recommendation?.template.id === template.id}
                      recommendationReason={recommendation?.reason}
                      isApplying={applyingId === template.id}
                      onSelect={() => handleSelect(template)}
                      onPreview={() => setPreviewId(template.id)}
                    />
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      )}

      <TemplatePreviewModal
        cv={cv}
        templateId={previewTemplate?.id ?? null}
        templateName={previewTemplate?.name}
        isSelected={previewTemplate?.id === cv.template_id}
        isApplying={applyingId === previewTemplate?.id}
        onSelect={previewTemplate ? () => handleSelect(previewTemplate) : undefined}
        onClose={() => setPreviewId(null)}
      />
    </div>
  );
}
