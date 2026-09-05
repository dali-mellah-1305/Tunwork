"use client";

import { useEffect, useMemo, useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Spinner } from "@/components/ui/Spinner";
import { Tabs } from "@/components/ui/Tabs";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvTemplatesService } from "@/services/cvTemplates";
import { ApiError } from "@/types";
import type { CvTemplate, TemplateRecommendation } from "@/types/cvTemplate";
import { TemplateCard } from "./TemplateCard";
import { TemplateComparison } from "./TemplateComparison";
import { TemplateFilters, type TemplateFilterState } from "./TemplateFilters";
import { TemplatePreviewModal } from "./TemplatePreviewModal";
import styles from "./TemplateStep.module.css";

const TABS = [
  { value: "library", label: "Bibliothèque" },
  { value: "compare", label: "Comparer les modèles" },
];

// Filtres masques en-deca de ce nombre de modeles visibles, pour ne pas
// surcharger l'interface d'une petite bibliotheque (voir plan4.md §17).
const FILTERS_MIN_TEMPLATES = 6;

const DEFAULT_FILTERS: TemplateFilterState = { family: "all", atsOnly: false, noPhotoOnly: false, market: "all" };

/**
 * Etape "Choisir le modèle de CV" du parcours guide, inseree juste avant
 * l'apercu final (voir plan4.md §6). Le choix s'ecrit via `applyStyle`
 * (memes canal et versionnement que le panneau Design) : changer de modele
 * n'affecte jamais les donnees du CV, seulement sa presentation.
 */
export function TemplateStep() {
  const { cv, applyStyle } = useCvEditor();
  const { showToast } = useToast();

  const [templates, setTemplates] = useState<CvTemplate[] | null>(null);
  const [recommendation, setRecommendation] = useState<TemplateRecommendation | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<string>("library");
  const [filters, setFilters] = useState<TemplateFilterState>(DEFAULT_FILTERS);
  const [applyingId, setApplyingId] = useState<string | null>(null);
  const [previewId, setPreviewId] = useState<string | null>(null);

  useEffect(() => {
    if (!cv) return;
    let cancelled = false;

    Promise.all([cvTemplatesService.list(cv.template_id), cvTemplatesService.recommendation(cv.id)])
      .then(([templateList, reco]) => {
        if (cancelled) return;
        setTemplates(templateList);
        setRecommendation(reco);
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

  const filteredTemplates = useMemo(() => {
    if (!templates) return [];
    return templates.filter((template) => {
      if (filters.family !== "all" && template.family !== filters.family) return false;
      if (filters.atsOnly && template.ats_level !== "safe") return false;
      if (filters.noPhotoOnly && template.photo_allowed) return false;
      if (filters.market !== "all" && !template.target_markets.includes(filters.market)) return false;
      return true;
    });
  }, [templates, filters]);

  async function handleSelect(template: CvTemplate) {
    if (!cv || applyingId) return;
    setApplyingId(template.id);
    try {
      await applyStyle({ template_id: template.id, label: `Modèle : ${template.name}` });
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "Le modèle n'a pas pu être appliqué.", "error");
    } finally {
      setApplyingId(null);
    }
  }

  if (!cv) return null;

  if (loadError) {
    return <Alert variant="error">{loadError}</Alert>;
  }

  if (!templates) {
    return (
      <div className={styles.loading}>
        <Spinner size={24} />
      </div>
    );
  }

  const previewTemplate = templates.find((template) => template.id === previewId) ?? null;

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
          {templates.length > FILTERS_MIN_TEMPLATES ? (
            <TemplateFilters value={filters} onChange={setFilters} markets={markets} />
          ) : null}

          {filteredTemplates.length === 0 ? (
            <Alert variant="info">Aucun modèle ne correspond à ces filtres.</Alert>
          ) : (
            <div className={styles.grid}>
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
        </div>
      )}

      <TemplatePreviewModal
        cv={cv}
        templateId={previewTemplate?.id ?? null}
        templateName={previewTemplate?.name}
        onClose={() => setPreviewId(null)}
      />
    </div>
  );
}
