"use client";

import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { Textarea } from "@/components/ui/Textarea";
import { OptionChecklist } from "@/components/cv-editor/shared/OptionChecklist";
import { ProposalList } from "@/components/cv-editor/shared/ProposalList";
import { SegmentedControl } from "@/components/cv-editor/shared/SegmentedControl";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvImproveService } from "@/services/cvImprove";
import { ApiError } from "@/types";
import type { ImproveCatalog, ImproveResult } from "@/types/cvImprove";
import type { CheckedProposal, VersionSource } from "@/types/cvVersion";
import { newGenerationId } from "@/utils/generationId";
import { quotaToastMessage } from "@/utils/quotaMessage";
import styles from "./ImprovePanel.module.css";

const DEFAULT_SECTIONS = ["summary", "experiences", "education", "projects"];

interface ImprovePanelProps {
  kind: "content" | "form";
  onClose: () => void;
  /** Pre-selectionne les sections (ex. depuis une recommandation du Bouton 3 "Analyser"). */
  initialSections?: string[];
  /** `null` = toutes les experiences des sections preselectionnees ; `undefined` = comportement par defaut. */
  initialExperienceIndexes?: number[] | null;
}

/**
 * Boutons 2 (Contenu) et 3 (Forme). Les deux partagent ce panneau : ils
 * different par leur catalogue d'options et par le type de version produite,
 * jamais par leur interaction.
 *
 * Principe directeur : le candidat CHOISIT dans un catalogue, il n'écrit pas.
 * La saisie libre reste accessible, repliée sous « Autre demande », et n'est
 * jamais l'interaction principale.
 */
export function ImprovePanel({ kind, onClose, initialSections, initialExperienceIndexes }: ImprovePanelProps) {
  const { cv, applyProposals } = useCvEditor();
  const { showToast } = useToast();

  const [catalog, setCatalog] = useState<ImproveCatalog | null>(null);
  const [sections, setSections] = useState<Set<string>>(new Set(initialSections ?? DEFAULT_SECTIONS));
  const [experienceIndexes, setExperienceIndexes] = useState<Set<number> | null>(
    initialExperienceIndexes ? new Set(initialExperienceIndexes) : null
  );
  const [options, setOptions] = useState<Set<string>>(new Set());
  const [parameters, setParameters] = useState<Record<string, string>>({});
  const [showFreeNote, setShowFreeNote] = useState(false);
  const [freeNote, setFreeNote] = useState("");

  const [isRunning, setIsRunning] = useState(false);
  const [isApplying, setIsApplying] = useState(false);
  const [result, setResult] = useState<ImproveResult | null>(null);
  const [quotaBlocked, setQuotaBlocked] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const load = kind === "content" ? cvImproveService.contentCatalog : cvImproveService.formCatalog;
    load(cv!.id)
      .then((loaded) => {
        if (cancelled) return;
        setCatalog(loaded);
        setParameters(
          Object.fromEntries(loaded.parameters.map((parameter) => [parameter.key, parameter.default]))
        );
        // Les corrections déterministes sont cochées d'office : elles ne
        // peuvent rien casser et n'appellent pas l'assistant.
        setOptions(
          new Set(
            loaded.groups.flatMap((group) =>
              group.options.filter((option) => option.deterministic).map((option) => option.key)
            )
          )
        );
      })
      .catch((error) => {
        if (!cancelled) {
          showToast(
            error instanceof ApiError ? error.message : "Impossible de charger les options.",
            "error"
          );
        }
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [kind]);

  const selectedSections = useMemo(() => Array.from(sections), [sections]);

  function toggleSection(key: string) {
    setSections((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  function toggleOption(key: string, isSelected: boolean) {
    setOptions((current) => {
      const next = new Set(current);
      if (isSelected) next.add(key);
      else next.delete(key);
      return next;
    });
  }

  function toggleExperience(index: number) {
    setExperienceIndexes((current) => {
      const all = catalog?.experiences?.map((item) => item.order_index) ?? [];
      const next = new Set(current ?? all);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next.size === all.length ? null : next;
    });
  }

  async function run() {
    setIsRunning(true);
    setResult(null);
    setQuotaBlocked(false);
    try {
      const payload = {
        sections: selectedSections,
        experience_indexes: experienceIndexes ? Array.from(experienceIndexes) : null,
        options: Array.from(options),
        free_note: showFreeNote && freeNote.trim() ? freeNote.trim() : null,
      };
      const generationId = newGenerationId();
      const response =
        kind === "content"
          ? await cvImproveService.improveContent(cv!.id, { ...payload, ...parameters }, generationId)
          : await cvImproveService.improveForm(cv!.id, { ...payload, ...parameters }, generationId);
      setResult(response);
      if (response.quota) {
        showToast(quotaToastMessage(response.quota), "success");
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 429) {
        setQuotaBlocked(true);
        showToast(error.message, "error");
      } else if (error instanceof ApiError && error.status === 503) {
        showToast("Le service IA est momentanément indisponible.", "error");
      } else {
        showToast(error instanceof ApiError ? error.message : "L'analyse a échoué.", "error");
      }
    } finally {
      setIsRunning(false);
    }
  }

  async function handleApply(proposalIds: string[]) {
    if (!result) return;
    setIsApplying(true);
    try {
      const source: VersionSource = kind === "content" ? "content" : "form";
      const applied = await applyProposals(result.proposals as CheckedProposal[], proposalIds, source);
      showToast(`${applied.applied.length} modification(s) appliquée(s).`, "success");
      setResult(null);
      onClose();
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "L'application a échoué.", "error");
    } finally {
      setIsApplying(false);
    }
  }

  if (isRunning) {
    const count = catalog?.experiences?.length ?? 0;
    return (
      <div className={styles.loading}>
        <Spinner size={22} />
        <span>
          {kind === "content"
            ? `Analyse de votre CV${count ? ` et de vos ${count} expérience${count > 1 ? "s" : ""}` : ""}…`
            : "Relecture de votre CV…"}
          <br />
          Cela peut prendre une à deux minutes.
        </span>
      </div>
    );
  }

  if (result) {
    return (
      <div className={styles.root}>
        {!result.ai_available ? (
          <p className={styles.offlineNotice}>
            L&rsquo;assistant est momentanément indisponible : seules les corrections automatiques de
            cohérence sont proposées ci-dessous.
          </p>
        ) : null}

        {result.missing_info.length > 0 ? (
          <div className={styles.missingInfo}>
            <span className={styles.missingTitle}>
              Informations manquantes — l&rsquo;assistant préfère demander plutôt qu&rsquo;inventer
            </span>
            <ul className={styles.missingList}>
              {result.missing_info.map((item, index) => (
                <li key={index}>{item.question}</li>
              ))}
            </ul>
          </div>
        ) : null}

        <ProposalList
          proposals={result.proposals}
          isApplying={isApplying}
          onApply={handleApply}
          onRegenerate={run}
          onCancel={() => setResult(null)}
        />
      </div>
    );
  }

  if (!catalog) {
    return (
      <div className={styles.loading}>
        <Spinner size={20} />
      </div>
    );
  }

  const aiOptionCount = catalog.groups
    .flatMap((group) => group.options)
    .filter((option) => !option.deterministic && options.has(option.key)).length;

  return (
    <div className={styles.root}>
      {catalog.sections && catalog.sections.length > 0 ? (
        <section className={styles.block}>
          <h3 className={styles.blockTitle}>Sections à retravailler</h3>
          <div className={styles.chips}>
            {catalog.sections.map((section) => (
              <button
                key={section.key}
                type="button"
                className={[styles.chip, sections.has(section.key) ? styles.chipActive : ""]
                  .filter(Boolean)
                  .join(" ")}
                onClick={() => toggleSection(section.key)}
                aria-pressed={sections.has(section.key)}
              >
                {section.label}
              </button>
            ))}
          </div>

          {sections.has("experiences") && catalog.experiences && catalog.experiences.length > 1 ? (
            <div className={styles.experienceList}>
              {catalog.experiences.map((experience) => {
                const checked = experienceIndexes === null || experienceIndexes.has(experience.order_index);
                return (
                  <label
                    key={experience.order_index}
                    className={styles.experienceItem}
                    htmlFor={`exp-${experience.order_index}`}
                  >
                    <input
                      id={`exp-${experience.order_index}`}
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleExperience(experience.order_index)}
                    />
                    {experience.label}
                    {experience.is_current ? <span className={styles.currentBadge}>actuel</span> : null}
                  </label>
                );
              })}
            </div>
          ) : null}
        </section>
      ) : null}

      <section className={styles.block}>
        <h3 className={styles.blockTitle}>
          {kind === "content" ? "Améliorations souhaitées" : "Corrections souhaitées"}
        </h3>
        <OptionChecklist
          groups={catalog.groups}
          selected={options}
          onToggle={toggleOption}
          idPrefix={kind}
        />
      </section>

      <section className={styles.block}>
        <h3 className={styles.blockTitle}>Paramètres</h3>
        <div className={styles.parameters}>
          {catalog.parameters.map((parameter) => (
            <SegmentedControl
              key={parameter.key}
              name={parameter.key}
              label={parameter.label}
              options={parameter.options}
              value={parameters[parameter.key] ?? parameter.default}
              onChange={(value) =>
                setParameters((current) => ({ ...current, [parameter.key]: value }))
              }
            />
          ))}
        </div>
      </section>

      {showFreeNote ? (
        <div className={styles.freeNote}>
          <Textarea
            rows={2}
            maxLength={catalog.free_note_max_length}
            placeholder="Ex. « Insiste sur mon expérience de management. »"
            value={freeNote}
            onChange={(event) => setFreeNote(event.target.value)}
            autoFocus
          />
          <span className={styles.freeNoteHint}>
            Consigne complémentaire, {catalog.free_note_max_length} caractères maximum. Les options
            cochées ci-dessus restent la demande principale.
          </span>
        </div>
      ) : (
        <button type="button" className={styles.freeNoteToggle} onClick={() => setShowFreeNote(true)}>
          + Autre demande
        </button>
      )}

      <div className={styles.footer}>
        <Button type="button" variant="ghost" onClick={onClose}>
          Annuler
        </Button>
        <div className={styles.spacer} />
        <span className={styles.selectionHint}>
          {options.size === 0
            ? "Cochez au moins une option"
            : `${options.size} option${options.size > 1 ? "s" : ""} · ${
                aiOptionCount === 0 ? "aucun appel à l'assistant" : "assistant sollicité"
              }`}
        </span>
        <Button type="button" onClick={run} disabled={options.size === 0 || sections.size === 0 || quotaBlocked}>
          Analyser
        </Button>
      </div>
    </div>
  );
}
