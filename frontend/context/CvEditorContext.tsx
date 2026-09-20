"use client";

import { createContext, useCallback, useEffect, useMemo, useRef, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";
import { cvService } from "@/services/cv";
import { cvVersionService } from "@/services/cvVersions";
import { cvImproveService, type StyleUpdate } from "@/services/cvImprove";
import { useDebouncedAutosave, type SaveStatus } from "@/hooks/useDebouncedAutosave";
import {
  clearImportFieldWarnings,
  readImportFieldWarnings,
  type ImportFieldWarnings,
} from "@/utils/cvImportConfidence";
import { ApiError } from "@/types";
import type {
  Cv,
  CvCertification,
  CvCustomSection,
  CvEducation,
  CvExperience,
  CvLanguage,
  CvProject,
  CvSkill,
  CvUpdatePayload,
} from "@/types/cv";
import type { Proposal, ProposalApplyResult, VersionSource } from "@/types/cvVersion";

function pickCoreUpdatePayload(cv: Cv): CvUpdatePayload {
  return {
    name: cv.name,
    status: cv.status,
    language: cv.language,
    first_name: cv.first_name,
    last_name: cv.last_name,
    headline: cv.headline,
    email: cv.email,
    phone: cv.phone,
    address: cv.address,
    city: cv.city,
    postal_code: cv.postal_code,
    country: cv.country,
    region: cv.region,
    age: cv.age,
    birth_date: cv.birth_date,
    driving_license: cv.driving_license,
    nationality: cv.nationality,
    website_url: cv.website_url,
    portfolio_url: cv.portfolio_url,
    linkedin_url: cv.linkedin_url,
    github_url: cv.github_url,
    other_links: cv.other_links,
    visible_optional_fields: cv.visible_optional_fields,
    professional_summary: cv.professional_summary,
    professional_objective: cv.professional_objective,
    years_experience: cv.years_experience,
    target_job_title: cv.target_job_title,
    target_job_description: cv.target_job_description,
    target_sector: cv.target_sector,
    target_experience_level: cv.target_experience_level,
    design_settings: cv.design_settings,
    sections_order: cv.sections_order,
    hidden_sections: cv.hidden_sections,
  };
}

/**
 * Un canal d'autosave pour une section repetable : met a jour l'etat local
 * du CV immediatement (optimiste), puis programme un remplacement en masse
 * debounce. On ne relit jamais la reponse serveur dans l'etat local : les
 * `id` server changent a chaque sauvegarde (cf. decision d'architecture) et
 * l'etat local, cle sur `client_id`, reste la source de verite entre deux
 * sauvegardes.
 */
function useSectionChannel<K extends keyof Cv>(
  cvId: number,
  field: K,
  replace: (cvId: number, items: Cv[K], init?: RequestInit) => Promise<unknown>,
  setCv: Dispatch<SetStateAction<Cv | null>>
) {
  const autosave = useDebouncedAutosave<Cv[K]>((items, options) =>
    replace(cvId, items, options?.keepalive ? { keepalive: true } : undefined)
  );

  const update = useCallback(
    (items: Cv[K]) => {
      setCv((current) => {
        if (!current) return current;
        return { ...current, [field]: items };
      });
      autosave.schedule(items);
    },
    [autosave, field, setCv]
  );

  return { status: autosave.status, update, flush: autosave.flush };
}

export interface CvEditorContextValue {
  cv: Cv | null;
  isLoading: boolean;
  loadError: string | null;
  saveStatus: SaveStatus;
  reload: () => Promise<void>;
  /**
   * Force la sauvegarde immediate de tout ce qui est en attente (tous les
   * canaux), sans attendre le debounce. Ne fait aucune requete pour un canal
   * deja a jour. Retourne `true` uniquement si tout est effectivement
   * persiste - a utiliser avant toute navigation qui doit garantir que rien
   * n'est perdu (bouton "Suivant" du wizard, finalisation).
   */
  flushPending: () => Promise<boolean>;
  /** Vrai s'il existe une version anterieure vers laquelle revenir. */
  canUndo: boolean;
  /** Vrai si une modification vient d'etre annulee et peut etre retablie. */
  canRedo: boolean;
  undo: () => Promise<void>;
  redo: () => Promise<void>;
  /**
   * Applique les propositions retenues en une seule version, puis resynchronise
   * l'etat local depuis le serveur. Chemin d'ecriture unique des actions
   * d'amelioration : le validateur anti-invention tourne cote serveur.
   */
  applyProposals: (
    proposals: Proposal[],
    proposalIds: string[],
    source: VersionSource,
    label?: string
  ) => Promise<ProposalApplyResult>;
  /**
   * Applique des reglages de mise en forme (bouton Design). Ecriture directe
   * et versionnee : un reglage de forme est immediatement visible et sans
   * risque factuel, le soumettre a une revue avant/apres n'apporterait rien.
   */
  applyStyle: (update: StyleUpdate) => Promise<void>;
  updateCore: (patch: CvUpdatePayload) => void;
  setPhotoUrl: (photoUrl: string | null) => void;
  updateExperiences: (items: CvExperience[]) => void;
  updateEducation: (items: CvEducation[]) => void;
  updateSkills: (items: CvSkill[]) => void;
  updateLanguages: (items: CvLanguage[]) => void;
  updateCertifications: (items: CvCertification[]) => void;
  updateProjects: (items: CvProject[]) => void;
  updateCustomSections: (items: CvCustomSection[]) => void;
  /**
   * Champs/entrées à confiance d'extraction faible, pour un CV qui vient
   * d'être importé (`null` sinon, ou une fois vérifiés). Purement indicatif -
   * n'affecte jamais la validation ni la sauvegarde. Voir `cvImportConfidence.ts`.
   */
  importFieldWarnings: ImportFieldWarnings | null;
  /** À appeler une fois que le candidat a relu/corrigé les champs signalés. */
  dismissImportFieldWarnings: () => void;
}

export const CvEditorContext = createContext<CvEditorContextValue | undefined>(undefined);

export function CvEditorProvider({ cvId, children }: { cvId: number; children: ReactNode }) {
  const [cv, setCv] = useState<Cv | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [canUndo, setCanUndo] = useState(false);
  const [canRedo, setCanRedo] = useState(false);
  const [importFieldWarnings, setImportFieldWarnings] = useState<ImportFieldWarnings | null>(() =>
    readImportFieldWarnings(cvId)
  );
  const dismissImportFieldWarnings = useCallback(() => {
    clearImportFieldWarnings(cvId);
    setImportFieldWarnings(null);
  }, [cvId]);
  // Serialise les mutations de style/historique : ces trois actions ecrivent
  // une version et relisent le CV entier, les entrelacer produirait un etat
  // local correspondant a aucune des deux ecritures.
  const styleMutationLockRef = useRef(false);
  // Lu apres un `await` pour detecter un changement de CV en cours de requete
  // (une valeur capturee dans la closure resterait celle du rendu d'origine).
  const cvIdRef = useRef(cvId);
  cvIdRef.current = cvId;

  const load = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const loaded = await cvService.get(cvId);
      setCv(loaded);
    } catch (error) {
      setLoadError(error instanceof ApiError ? error.message : "Impossible de charger ce CV.");
    } finally {
      setIsLoading(false);
    }
  }, [cvId]);

  // L'etat des commandes Annuler/Retablir vit cote serveur (chaine de
  // versions) : on le relit plutot que de le deduire localement, sinon deux
  // onglets ouverts sur le meme CV afficheraient des commandes incoherentes.
  const refreshHistoryFlags = useCallback(async () => {
    try {
      const history = await cvVersionService.history(cvId);
      setCanUndo(history.can_undo);
      setCanRedo(history.can_redo);
    } catch {
      // L'historique est un confort : son indisponibilite ne doit jamais
      // empecher d'editer le CV.
    }
  }, [cvId]);

  useEffect(() => {
    load();
    refreshHistoryFlags();
  }, [load, refreshHistoryFlags]);

  const coreAutosave = useDebouncedAutosave<CvUpdatePayload>((patch, options) =>
    cvService.update(cvId, patch, options?.keepalive ? { keepalive: true } : undefined)
  );

  const updateCore = useCallback(
    (patch: CvUpdatePayload) => {
      setCv((current) => {
        if (!current) return current;
        const next = { ...current, ...patch };
        coreAutosave.schedule(pickCoreUpdatePayload(next));
        return next;
      });
    },
    [coreAutosave]
  );

  const setPhotoUrl = useCallback((photoUrl: string | null) => {
    setCv((current) => (current ? { ...current, photo_url: photoUrl } : current));
  }, []);

  const experiences = useSectionChannel(cvId, "experiences", cvService.replaceExperiences, setCv);
  const education = useSectionChannel(cvId, "education_entries", cvService.replaceEducation, setCv);
  const skills = useSectionChannel(cvId, "skills", cvService.replaceSkills, setCv);
  const languages = useSectionChannel(cvId, "languages", cvService.replaceLanguages, setCv);
  const certifications = useSectionChannel(cvId, "certifications", cvService.replaceCertifications, setCv);
  const projects = useSectionChannel(cvId, "projects", cvService.replaceProjects, setCv);
  const customSections = useSectionChannel(cvId, "custom_sections", cvService.replaceCustomSections, setCv);

  const statuses = [
    coreAutosave.status,
    experiences.status,
    education.status,
    skills.status,
    languages.status,
    certifications.status,
    projects.status,
    customSections.status,
  ];
  const saveStatus: SaveStatus = statuses.includes("saving")
    ? "saving"
    : statuses.includes("error")
      ? "error"
      : statuses.includes("saved")
        ? "saved"
        : "idle";

  const flushPending = useCallback(async () => {
    const results = await Promise.all([
      coreAutosave.flush(),
      experiences.flush(),
      education.flush(),
      skills.flush(),
      languages.flush(),
      certifications.flush(),
      projects.flush(),
      customSections.flush(),
    ]);
    return results.every(Boolean);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [coreAutosave, experiences, education, skills, languages, certifications, projects, customSections]);

  const undo = useCallback(async () => {
    // Vider la file d'autosave AVANT de remonter dans l'historique : une
    // ecriture encore en attente atterrirait apres l'annulation et
    // reappliquerait silencieusement ce que le candidat vient d'annuler.
    // Le booleen est verifie : un flush en echec doit bloquer l'annulation,
    // pas la laisser partir sur un etat serveur qu'on n'a pas pu confirmer.
    const saved = await flushPending();
    if (!saved) {
      throw new Error("Vos dernières modifications n'ont pas pu être enregistrées avant l'annulation.");
    }
    const restored = await cvVersionService.undo(cvId);
    setCv(restored);
    await refreshHistoryFlags();
  }, [cvId, flushPending, refreshHistoryFlags]);

  const redo = useCallback(async () => {
    const saved = await flushPending();
    if (!saved) {
      throw new Error("Vos dernières modifications n'ont pas pu être enregistrées avant le rétablissement.");
    }
    const restored = await cvVersionService.redo(cvId);
    setCv(restored);
    await refreshHistoryFlags();
  }, [cvId, flushPending, refreshHistoryFlags]);

  const applyProposals = useCallback(
    async (
      proposals: Proposal[],
      proposalIds: string[],
      source: VersionSource,
      label?: string
    ): Promise<ProposalApplyResult> => {
      const saved = await flushPending();
      if (!saved) {
        throw new Error("Vos dernières modifications n'ont pas pu être enregistrées avant cette application.");
      }
      const result = await cvVersionService.applyProposals(cvId, proposals, proposalIds, source, label);
      if (result.applied.length > 0) {
        // Le serveur a ecrit : on relit plutot que de rejouer les changements
        // localement, pour ne pas maintenir deux implementations de
        // l'application des propositions.
        setCv(await cvService.get(cvId));
      }
      setCanUndo(result.can_undo);
      setCanRedo(result.can_redo);
      return result;
    },
    [cvId, flushPending]
  );

  const applyStyle = useCallback(
    async (update: StyleUpdate) => {
      // Verrou SYNCHRONE : un `useState`/`disabled` ne protege pas de deux
      // clics dans le meme tick (les deux lisent la valeur d'avant le rendu).
      // Deux PATCH concurrents creeraient deux versions pour un seul choix.
      if (styleMutationLockRef.current) return;
      styleMutationLockRef.current = true;
      try {
        // La sauvegarde generale envoie `design_settings` (cf.
        // `pickCoreUpdatePayload`) : une ecriture encore en attente
        // atterrirait APRES ce PATCH et remettrait le preset precedent, avec
        // un `template_id` deja passe au nouveau modele - le CV afficherait
        // alors un modele et l'habillage d'un autre.
        const saved = await flushPending();
        if (!saved) {
          throw new Error(
            "Vos dernières modifications n'ont pas pu être enregistrées. Le modèle n'a pas été appliqué."
          );
        }
        const requestedCvId = cvId;
        const updated = await cvImproveService.updateStyle(cvId, update);
        // Changement de CV pendant la requete : la reponse ne concerne plus
        // le CV affiche, l'appliquer ecraserait l'etat du nouveau.
        if (requestedCvId !== cvIdRef.current) return;
        setCv(updated);
        await refreshHistoryFlags();
      } finally {
        styleMutationLockRef.current = false;
      }
    },
    [cvId, flushPending, refreshHistoryFlags]
  );

  const value: CvEditorContextValue = useMemo(
    () => ({
      cv,
      isLoading,
      loadError,
      saveStatus,
      reload: async () => { await load(); await refreshHistoryFlags(); },
      flushPending,
      canUndo,
      canRedo,
      undo,
      redo,
      applyProposals,
      applyStyle,
      updateCore,
      setPhotoUrl,
      updateExperiences: experiences.update,
      updateEducation: education.update,
      updateSkills: skills.update,
      updateLanguages: languages.update,
      updateCertifications: certifications.update,
      updateProjects: projects.update,
      updateCustomSections: customSections.update,
      importFieldWarnings,
      dismissImportFieldWarnings,
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [cv, isLoading, loadError, saveStatus, canUndo, canRedo, importFieldWarnings, dismissImportFieldWarnings]
  );

  return <CvEditorContext.Provider value={value}>{children}</CvEditorContext.Provider>;
}
