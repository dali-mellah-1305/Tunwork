"use client";

import { useEffect, useState } from "react";
import { Container } from "@/components/layout/Container";
import { Skeleton } from "@/components/ui/Skeleton";
import { Alert } from "@/components/ui/Alert";
import { Pagination } from "@/components/ui/Pagination";
import { EmptyState } from "@/components/dashboard/EmptyState";
import { adminService } from "@/services/admin";
import { ApiError } from "@/types";
import type { AiUsageByModelSeries, AiUsageCandidateRow, AiUsageModelRow, AiUsageSummary } from "@/types/admin";
import styles from "./page.module.css";

const PAGE_SIZE = 20;

function genericErrorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Une erreur est survenue. Merci de réessayer.";
}

function formatTokens(value: number | null | undefined): string {
  // An older API may not expose the weekly field yet. Missing usage is
  // unavailable, not zero; keep the rest of the dashboard usable.
  return typeof value === "number" && Number.isFinite(value)
    ? value.toLocaleString("fr-FR")
    : "Indisponible";
}

export default function AdminAiUsagePage() {
  const [summary, setSummary] = useState<AiUsageSummary | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);

  const [candidatePage, setCandidatePage] = useState(1);
  const [candidateItems, setCandidateItems] = useState<AiUsageCandidateRow[] | null>(null);
  const [candidateTotal, setCandidateTotal] = useState(0);
  const [candidateError, setCandidateError] = useState<string | null>(null);

  const [modelItems, setModelItems] = useState<AiUsageModelRow[] | null>(null);
  const [modelError, setModelError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    adminService
      .getAiUsageSummary()
      .then((result) => {
        if (!cancelled) setSummary(result);
      })
      .catch((error) => {
        if (!cancelled) setSummaryError(genericErrorMessage(error));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    adminService
      .getAiUsageByCandidate(candidatePage, PAGE_SIZE)
      .then((result) => {
        if (cancelled) return;
        setCandidateItems(result.items);
        setCandidateTotal(result.total);
      })
      .catch((error) => {
        if (!cancelled) setCandidateError(genericErrorMessage(error));
      });
    return () => {
      cancelled = true;
    };
  }, [candidatePage]);

  useEffect(() => {
    let cancelled = false;
    adminService
      .getAiUsageByModel()
      .then((result: AiUsageByModelSeries) => {
        if (!cancelled) setModelItems(result.items);
      })
      .catch((error) => {
        if (!cancelled) setModelError(genericErrorMessage(error));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const candidateTotalPages = Math.max(1, Math.ceil(candidateTotal / PAGE_SIZE));

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <h1 className={styles.title}>Consommation IA</h1>
        <p className={styles.subtitle}>Tokens consommés par les générations et améliorations de CV assistées par IA.</p>
      </div>

      {summaryError ? (
        <Alert variant="error">{summaryError}</Alert>
      ) : (
        <div className={styles.grid}>
          <div className={styles.card}>
            <span className={styles.cardLabel}>Tokens aujourd&apos;hui</span>
            {summary ? (
              <span className={styles.cardValue}>{formatTokens(summary.today.total_tokens)}</span>
            ) : (
              <Skeleton height={36} width={100} />
            )}
          </div>
          <div className={styles.card}>
            <span className={styles.cardLabel}>Tokens ce mois</span>
            {summary ? (
              <span className={styles.cardValue}>{formatTokens(summary.month.total_tokens)}</span>
            ) : (
              <Skeleton height={36} width={100} />
            )}
          </div>
        </div>
      )}

      <div className={styles.section}>
        <h2 className={styles.sectionTitle}>Consommation par candidat</h2>
        <p className={styles.subtitle}>Tokens par période. Cette semaine : depuis lundi à 00:00 UTC. Classement par consommation du mois.</p>
        {candidateError ? (
          <Alert variant="error">{candidateError}</Alert>
        ) : candidateItems === null ? (
          <div className={styles.tableWrap}>
            <Skeleton height={200} />
          </div>
        ) : candidateItems.length === 0 ? (
          <EmptyState
            title="Aucune consommation enregistrée ce mois-ci ou cette semaine."
            description="Les tokens consommés par les candidats apparaîtront ici après leur première génération IA."
          />
        ) : (
          <>
            <div className={styles.tableWrap}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>Candidat</th>
                    <th>Email</th>
                    <th className={styles.numeric}>Aujourd&apos;hui</th>
                    <th className={styles.numeric}>Cette semaine</th>
                    <th className={styles.numeric}>Ce mois</th>
                  </tr>
                </thead>
                <tbody>
                  {candidateItems.map((row) => (
                    <tr key={row.user_id}>
                      <td>{row.full_name}</td>
                      <td>{row.email}</td>
                      <td className={styles.numeric}>{formatTokens(row.today_tokens)}</td>
                      <td className={styles.numeric}>{formatTokens(row.week_tokens)}</td>
                      <td className={styles.numeric}>{formatTokens(row.month_tokens)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={candidatePage} totalPages={candidateTotalPages} onChange={setCandidatePage} />
          </>
        )}
      </div>

      <div className={styles.section}>
        <h2 className={styles.sectionTitle}>Consommation par modèle</h2>
        <p className={styles.subtitle}>Modèles configurés, modèles utilisés et références Gemini de Cavi. Les totaux comptent uniquement les tokens enregistrés par TunWork ; les anciens appels externes de Cavi ne sont pas inclus.</p>
        {modelError ? (
          <Alert variant="error">{modelError}</Alert>
        ) : modelItems === null ? (
          <div className={styles.tableWrap}>
            <Skeleton height={160} />
          </div>
        ) : modelItems.length === 0 ? (
          <EmptyState
            title="Aucune consommation enregistrée."
            description="La répartition par fournisseur et par modèle apparaîtra ici après la première génération IA."
          />
        ) : (
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>Fournisseur</th>
                  <th>Modèle</th>
                  <th>Configuration</th>
                  <th className={styles.numeric}>Aujourd&apos;hui</th>
                  <th className={styles.numeric}>Ce mois</th>
                </tr>
              </thead>
              <tbody>
                {modelItems.map((row) => (
                  <tr key={`${row.provider}/${row.model}`}>
                    <td>{row.provider}</td>
                    <td>{row.model}{row.is_cavi_model ? " · Cavi" : ""}</td>
                    <td>{row.is_configured === undefined ? "Indisponible" : row.is_configured ? "Configuré" : row.is_cavi_model ? "Référence Cavi (non configuré)" : "Non configuré"}</td>
                    <td className={styles.numeric}>{formatTokens(row.today_tokens)}</td>
                    <td className={styles.numeric}>{formatTokens(row.month_tokens)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Container>
  );
}
