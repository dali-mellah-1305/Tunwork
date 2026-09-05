"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Spinner } from "@/components/ui/Spinner";
import { Textarea } from "@/components/ui/Textarea";
import { SegmentedControl } from "@/components/cv-editor/shared/SegmentedControl";
import { ProposalList } from "@/components/cv-editor/shared/ProposalList";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvImproveService } from "@/services/cvImprove";
import { ApiError } from "@/types";
import {
  COUNTRY_OPTIONS,
  SEVERITY_LABELS,
  type AuditIssue,
  type AuditReport,
  type CountryProfile,
  type Severity,
  type SubScoreKey,
} from "@/types/cvImprove";
import type { CheckedProposal } from "@/types/cvVersion";
import styles from "./AnalyzePanel.module.css";

const SEVERITY_ORDER: Severity[] = ["blocking", "important", "minor"];

// Ordre d'affichage des 8 sous-scores, aligne sur celui decrit au candidat.
const SUB_SCORE_ORDER: SubScoreKey[] = [
  "impact",
  "clarity",
  "relevance",
  "redaction",
  "skills",
  "structure",
  "ats",
  "personalization",
];

interface ImproveScope {
  sections: string[];
  experienceIndexes?: number[] | null;
}

/** Deduit une portee pour le bouton "Ameliorer avec l'IA" depuis le `target` d'une anomalie. */
function scopeForTarget(target: string | null): ImproveScope | null {
  if (!target) return null;
  if (target === "summary" || target === "objective") return { sections: ["summary"] };
  if (target === "headline") return { sections: ["headline"] };
  const experienceMatch = target.match(/^experience:(\d+)\./);
  if (experienceMatch) return { sections: ["experiences"], experienceIndexes: [Number(experienceMatch[1])] };
  if (target.startsWith("education:")) return { sections: ["education"] };
  if (target.startsWith("project:")) return { sections: ["projects"] };
  if (target.startsWith("custom_section:")) return { sections: ["custom"] };
  return null;
}

function scoreClass(score: number): string {
  if (score >= 80) return styles.scoreGood;
  if (score >= 55) return styles.scoreMid;
  return styles.scoreBad;
}

function scoreLabel(score: number): string {
  if (score >= 80) return "Prêt à envoyer";
  if (score >= 55) return "Quelques points à corriger";
  return "Corrections nécessaires";
}

interface AnalyzePanelProps {
  onClose: () => void;
  onOpenDesign: () => void;
  onImprove: (scope: ImproveScope) => void;
}

/**
 * Bouton 3 - Analyser mon CV. Fusionne l'ancien audit deterministe (score
 * /100, anomalies par gravite) et l'ancien score ATS (mots-cles d'une offre) :
 * un seul diagnostic, jamais une modification directe. Commence par un scan,
 * pas par un menu - le candidat choisit quoi corriger parmi ce qui a ete
 * trouve, jamais quoi chercher.
 */
export function AnalyzePanel({ onClose, onOpenDesign, onImprove }: AnalyzePanelProps) {
  const { cv, applyProposals } = useCvEditor();
  const { showToast } = useToast();

  const [report, setReport] = useState<AuditReport | null>(null);
  const [country, setCountry] = useState<CountryProfile>((cv?.country_profile as CountryProfile) ?? "FR");
  const [jobDescription, setJobDescription] = useState("");
  const [isScanning, setIsScanning] = useState(true);
  const [severityFilter, setSeverityFilter] = useState<Severity | "all">("all");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [choices, setChoices] = useState<Record<string, string>>({});
  const [proposals, setProposals] = useState<CheckedProposal[] | null>(null);
  const [isApplying, setIsApplying] = useState(false);

  const scan = useCallback(
    async (target: CountryProfile, jobDesc: string) => {
      setIsScanning(true);
      try {
        const result = await cvImproveService.audit(cv!.id, target, jobDesc.trim() || undefined);
        setReport(result);
        setSelected(
          new Set(result.issues.filter((issue) => issue.fix_mode === "auto").map((issue) => issue.id))
        );
      } catch (error) {
        showToast(error instanceof ApiError ? error.message : "L'analyse a échoué.", "error");
      } finally {
        setIsScanning(false);
      }
    },
    [cv, showToast]
  );

  useEffect(() => {
    scan(country, jobDescription);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const visible = useMemo(() => {
    if (!report) return [];
    return severityFilter === "all"
      ? report.issues
      : report.issues.filter((issue) => issue.severity === severityFilter);
  }, [report, severityFilter]);

  const autoSelectedCount = useMemo(
    () => (report ? report.issues.filter((i) => i.fix_mode === "auto" && selected.has(i.id)).length : 0),
    [report, selected]
  );

  function toggle(id: string, isSelected: boolean) {
    setSelected((current) => {
      const next = new Set(current);
      if (isSelected) next.add(id);
      else next.delete(id);
      return next;
    });
  }

  async function handleFix() {
    if (!report) return;
    const ids = report.issues
      .filter((issue) => issue.fix_mode === "auto" && selected.has(issue.id))
      .map((issue) => issue.id);
    if (ids.length === 0) return;

    setIsApplying(true);
    try {
      setProposals(await cvImproveService.auditFix(cv!.id, ids, country));
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "La correction a échoué.", "error");
    } finally {
      setIsApplying(false);
    }
  }

  async function handleApply(proposalIds: string[]) {
    if (!proposals) return;
    setIsApplying(true);
    try {
      const result = await applyProposals(proposals, proposalIds, "fixes");
      showToast(`${result.applied.length} correction(s) appliquée(s).`, "success");
      setProposals(null);
      await scan(country, jobDescription);
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "L'application a échoué.", "error");
    } finally {
      setIsApplying(false);
    }
  }

  async function handleResolveChoice(issue: AuditIssue) {
    const value = choices[issue.id];
    if (value === undefined || !cv) return;

    const keep = Number(value);
    setIsApplying(true);
    try {
      const { cvService } = await import("@/services/cv");
      await cvService.replaceExperiences(
        cv.id,
        cv.experiences.map((experience, index) => ({ ...experience, is_current: index === keep }))
      );
      showToast("Poste actuel mis à jour.", "success");
      await scan(country, jobDescription);
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "La correction a échoué.", "error");
    } finally {
      setIsApplying(false);
    }
  }

  if (proposals) {
    return <ProposalList proposals={proposals} isApplying={isApplying} onApply={handleApply} onCancel={() => setProposals(null)} />;
  }

  if (isScanning && !report) {
    return (
      <div className={styles.loading}>
        <Spinner size={20} /> Analyse de votre CV…
      </div>
    );
  }

  if (!report) return null;

  const blockingCount = report.counts.blocking ?? 0;

  return (
    <div className={styles.root}>
      <div className={styles.contextRow}>
        <SegmentedControl
          name="country"
          label="Pays de candidature"
          options={COUNTRY_OPTIONS.map((option) => ({ value: option.value, label: option.label }))}
          value={country}
          onChange={(value) => {
            setCountry(value as CountryProfile);
            scan(value as CountryProfile, jobDescription);
          }}
          disabled={isScanning}
        />
        <span className={styles.contextHint}>
          Ce choix détermine les règles appliquées : photo, âge, nationalité, adresse.
        </span>
      </div>

      <FormField
        label="Offre d'emploi ciblée"
        htmlFor="analyze-job-description"
        hint="Optionnel — active les sous-scores Pertinence et Personnalisation"
      >
        <div className={styles.jobRow}>
          <Textarea
            id="analyze-job-description"
            rows={3}
            maxLength={5000}
            value={jobDescription}
            onChange={(event) => setJobDescription(event.target.value)}
          />
          <Button type="button" small variant="secondary" onClick={() => scan(country, jobDescription)} disabled={isScanning}>
            Analyser avec cette offre
          </Button>
        </div>
      </FormField>

      <div className={styles.summary}>
        <div className={[styles.scoreCircle, scoreClass(report.score)].join(" ")}>{report.score}</div>
        <div className={styles.scoreText}>
          <p className={styles.scoreLabel}>{scoreLabel(report.score)}</p>
          <p className={styles.scoreHint}>Score sur 100, calculé sans IA — le même CV donne toujours le même score.</p>
        </div>
        <div className={styles.counts}>
          {SEVERITY_ORDER.map((severity) => {
            const count = report.counts[severity] ?? 0;
            if (count === 0) return null;
            const pill =
              severity === "blocking" ? styles.pillBlocking : severity === "important" ? styles.pillImportant : styles.pillMinor;
            return (
              <span key={severity} className={[styles.countPill, pill].join(" ")}>
                {count} {SEVERITY_LABELS[severity].toLowerCase()}
                {count > 1 ? "s" : ""}
              </span>
            );
          })}
        </div>
      </div>

      <div className={styles.subScores}>
        {SUB_SCORE_ORDER.map((key) => {
          const sub = report.sub_scores[key];
          if (!sub) return null;
          return (
            <div key={key} className={styles.subScoreCard}>
              <span className={styles.subScoreLabel}>{sub.label}</span>
              {sub.value === null ? (
                <span className={styles.subScoreUnavailable} title={sub.unavailable_reason ?? undefined}>
                  Non évalué
                </span>
              ) : (
                <span className={styles.subScoreValue}>{sub.value}</span>
              )}
            </div>
          );
        })}
      </div>

      {!report.spellcheck_available ? (
        <p className={styles.notice}>
          La vérification orthographique automatique n&rsquo;est pas active sur cette installation : les fautes de
          frappe ne sont pas détectées ici. Les incohérences, la compatibilité ATS, les champs manquants et les
          mentions à risque le sont.
        </p>
      ) : null}

      {report.issues.length === 0 ? (
        <p className={styles.clean}>Aucune anomalie détectée sur les règles analysées.</p>
      ) : (
        <>
          <div className={styles.filters}>
            <span className={styles.filterLabel}>Afficher :</span>
            <SegmentedControl
              name="severity"
              options={[
                { value: "all", label: "Tout" },
                ...SEVERITY_ORDER.filter((severity) => (report.counts[severity] ?? 0) > 0).map((severity) => ({
                  value: severity,
                  label: SEVERITY_LABELS[severity],
                })),
              ]}
              value={severityFilter}
              onChange={(value) => setSeverityFilter(value as Severity | "all")}
            />
          </div>

          <div className={styles.issues}>
            {visible.map((issue) => {
              const scope = issue.fix_mode === "none" ? scopeForTarget(issue.target) : null;
              return (
                <div key={issue.id} className={[styles.issue, styles[issue.severity]].join(" ")}>
                  {issue.fix_mode === "auto" ? (
                    <input
                      type="checkbox"
                      className={styles.issueCheckbox}
                      checked={selected.has(issue.id)}
                      onChange={(event) => toggle(issue.id, event.target.checked)}
                      aria-label={`Corriger : ${issue.title}`}
                    />
                  ) : (
                    <span className={styles.issueSpacer} />
                  )}

                  <div className={styles.issueBody}>
                    <span className={styles.issueCategory}>
                      {issue.category_label} · {SEVERITY_LABELS[issue.severity]}
                    </span>
                    <span className={styles.issueTitle}>{issue.title}</span>
                    <span className={styles.issueDetail}>{issue.detail}</span>
                  </div>

                  {issue.fix_mode === "redirect" && issue.fix?.panel === "design" ? (
                    <Button type="button" small variant="secondary" className={styles.issueAction} onClick={onOpenDesign}>
                      Ouvrir le Design
                    </Button>
                  ) : null}

                  {scope ? (
                    <Button
                      type="button"
                      small
                      variant="secondary"
                      className={styles.issueAction}
                      onClick={() => onImprove(scope)}
                    >
                      Améliorer avec l&rsquo;IA
                    </Button>
                  ) : null}

                  {issue.fix_mode === "choice" && issue.fix?.options ? (
                    <div className={styles.choiceRow}>
                      <label htmlFor={`choice-${issue.id}`}>{issue.fix.question}</label>
                      <select
                        id={`choice-${issue.id}`}
                        className={styles.choiceSelect}
                        value={choices[issue.id] ?? ""}
                        onChange={(event) => setChoices((current) => ({ ...current, [issue.id]: event.target.value }))}
                      >
                        <option value="">Choisir…</option>
                        {(issue.fix.options as { value: number; label: string }[]).map((option) => (
                          <option key={option.value} value={option.value}>
                            {option.label}
                          </option>
                        ))}
                      </select>
                      <Button
                        type="button"
                        small
                        onClick={() => handleResolveChoice(issue)}
                        disabled={choices[issue.id] === undefined || isApplying}
                      >
                        Corriger
                      </Button>
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>
        </>
      )}

      <div className={styles.footer}>
        <Button type="button" variant="ghost" onClick={onClose} disabled={isApplying}>
          Fermer
        </Button>
        <div className={styles.spacer} />
        <Button
          type="button"
          variant="secondary"
          onClick={() => scan(country, jobDescription)}
          isLoading={isScanning}
        >
          {isScanning ? "Analyse en cours…" : "Ré-analyser"}
        </Button>
        <Button type="button" onClick={handleFix} isLoading={isApplying} disabled={autoSelectedCount === 0}>
          {blockingCount > 0
            ? `Corriger ${autoSelectedCount} anomalie${autoSelectedCount > 1 ? "s" : ""}`
            : `Corriger la sélection (${autoSelectedCount})`}
        </Button>
      </div>
    </div>
  );
}
