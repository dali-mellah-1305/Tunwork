"use client";

import { useEffect, useRef, useState } from "react";
import { Container } from "@/components/layout/Container";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Checkbox } from "@/components/ui/Checkbox";
import { Input } from "@/components/ui/Input";
import { Pagination } from "@/components/ui/Pagination";
import { Skeleton } from "@/components/ui/Skeleton";
import { Tabs } from "@/components/ui/Tabs";
import { useToast } from "@/hooks/useToast";
import { adminService } from "@/services/admin";
import type { AdminNotification } from "@/types/notification";
import type { PeriodMode, ScrapingRun, ScrapingSourceInfo } from "@/types/scraping";
import { genericErrorMessage } from "@/utils/errorMessage";
import styles from "./page.module.css";

const HISTORY_PAGE_SIZE = 10;
const NOTIFICATIONS_PAGE_SIZE = 10;
const POLL_INTERVAL_MS = 3000;

const NOTIFICATION_LEVEL_LABELS: Record<string, string> = {
  error: "Erreur",
  warning: "Avertissement",
  info: "Info",
};

const STATUS_LABELS: Record<string, string> = {
  idle: "Inactif",
  running: "En cours",
  success: "Succès",
  partial_success: "Succès partiel",
  failed: "Échoué",
};

function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleString("fr-FR") : "—";
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function statusBadgeClass(status: string): string {
  const key = `status_${status}` as keyof typeof styles;
  return [styles.statusBadge, styles[key] ?? ""].filter(Boolean).join(" ");
}

export default function AdminScrapingPage() {
  const { showToast } = useToast();

  const [sources, setSources] = useState<ScrapingSourceInfo[] | null>(null);
  const [sourcesError, setSourcesError] = useState<string | null>(null);
  const [selectedSources, setSelectedSources] = useState<string[]>([]);
  const [selectionError, setSelectionError] = useState<string | null>(null);

  const [periodMode, setPeriodMode] = useState<PeriodMode>("today");
  const [startDate, setStartDate] = useState(todayIso());
  const [endDate, setEndDate] = useState(todayIso());
  const [periodError, setPeriodError] = useState<string | null>(null);

  const [isStarting, setIsStarting] = useState(false);
  // Un run independant par site selectionne (voir admin_scraping.py::start_scraping) :
  // suivis tous ensemble, chacun avec son propre statut/polling.
  const [activeRuns, setActiveRuns] = useState<ScrapingRun[]>([]);

  const [history, setHistory] = useState<ScrapingRun[] | null>(null);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [historyPage, setHistoryPage] = useState(1);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const [notifications, setNotifications] = useState<AdminNotification[] | null>(null);
  const [notificationsTotal, setNotificationsTotal] = useState(0);
  const [notificationsPage, setNotificationsPage] = useState(1);
  const [notificationsError, setNotificationsError] = useState<string | null>(null);
  const [markingReadId, setMarkingReadId] = useState<number | null>(null);

  const pollTimer = useRef<number | null>(null);
  const activeRunsRef = useRef<ScrapingRun[]>([]);
  activeRunsRef.current = activeRuns;

  function loadHistory(page: number) {
    setHistoryError(null);
    adminService
      .listScrapingRuns(page, HISTORY_PAGE_SIZE)
      .then((result) => {
        setHistory(result.items);
        setHistoryTotal(result.total);
        // Des scrapings deja actifs au chargement de la page (lances avant un
        // rechargement) doivent reprendre leur suivi, pas se faire oublier -
        // potentiellement plusieurs a la fois (un par site selectionne).
        const running = result.items.filter((run) => run.status === "running");
        if (running.length > 0 && activeRunsRef.current.length === 0) setActiveRuns(running);
      })
      .catch((error) => setHistoryError(genericErrorMessage(error)));
  }

  function loadNotifications(page: number) {
    setNotificationsError(null);
    adminService
      .listNotifications(page, NOTIFICATIONS_PAGE_SIZE)
      .then((result) => {
        setNotifications(result.items);
        setNotificationsTotal(result.total);
      })
      .catch((error) => setNotificationsError(genericErrorMessage(error)));
  }

  useEffect(() => {
    adminService
      .listScrapingSources()
      .then((result) => {
        setSources(result);
        if (result.length > 0) setSelectedSources([result[0].slug]);
      })
      .catch((error) => setSourcesError(genericErrorMessage(error)));
    loadHistory(1);
    loadNotifications(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    loadHistory(historyPage);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [historyPage]);

  useEffect(() => {
    loadNotifications(notificationsPage);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [notificationsPage]);

  async function handleMarkNotificationRead(notificationId: number) {
    setMarkingReadId(notificationId);
    try {
      await adminService.markNotificationRead(notificationId);
      loadNotifications(notificationsPage);
    } catch (error) {
      showToast(genericErrorMessage(error), "error");
    } finally {
      setMarkingReadId(null);
    }
  }

  function notifyRunOutcome(run: ScrapingRun) {
    // Pas d'icone ⚠/✓/ℹ en tete du message ici : le composant Toast en
    // ajoute deja une automatiquement selon la variante (voir Toast.tsx) -
    // en remettre une ici la doublait visuellement (⚠ ⚠, ✓ ✓...).
    if (run.status === "success") {
      showToast(
        `Scraping terminé — ${run.offers_created} nouvelle(s) offre(s), ${run.offers_updated} mise(s) à jour, ${run.duplicates_found} doublon(s) ignoré(s).`,
        "success"
      );
    } else if (run.status === "partial_success") {
      showToast(
        `Scraping terminé avec des erreurs — ${run.offers_created + run.offers_updated} offre(s) importée(s), ${run.offers_failed} non traitée(s).`,
        "info"
      );
    } else if (run.status === "failed") {
      showToast(`Scraping échoué — ${run.last_error ?? "consultez l'historique pour le détail."}`, "error");
    }
  }

  // Polling de tous les runs actifs jusqu'a un statut final (voir plan_scraping.md
  // section 8 : pas de connexion temps reel, un sondage simple suffit pour cette
  // echelle) - un site selectionne = un run independant, tous sondes ensemble.
  useEffect(() => {
    if (!activeRuns.some((run) => run.status === "running")) return;

    pollTimer.current = window.setTimeout(async () => {
      const current = activeRunsRef.current;
      const updated = await Promise.all(
        current.map((run) =>
          run.status === "running" ? adminService.getScrapingRun(run.id).catch(() => run) : Promise.resolve(run)
        )
      );
      setActiveRuns(updated);

      const justFinished = updated.filter(
        (run, index) => run.status !== "running" && current[index]?.status === "running"
      );
      justFinished.forEach(notifyRunOutcome);
      if (justFinished.length > 0) {
        setHistoryPage(1);
        loadHistory(1);
        setNotificationsPage(1);
        loadNotifications(1);
      }
    }, POLL_INTERVAL_MS);

    return () => {
      if (pollTimer.current) window.clearTimeout(pollTimer.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeRuns]);

  function toggleSource(slug: string) {
    setSelectedSources((current) =>
      current.includes(slug) ? current.filter((value) => value !== slug) : [...current, slug]
    );
  }

  function toggleSelectAll() {
    if (!sources) return;
    setSelectedSources((current) => (current.length === sources.length ? [] : sources.map((source) => source.slug)));
  }

  function validatePeriod(): boolean {
    if (periodMode !== "custom") {
      setPeriodError(null);
      return true;
    }
    if (!startDate || !endDate) {
      setPeriodError("Renseignez une date de début et une date de fin.");
      return false;
    }
    if (startDate > endDate) {
      setPeriodError("La date de début doit être antérieure ou égale à la date de fin.");
      return false;
    }
    if (endDate > todayIso()) {
      setPeriodError("La date de fin ne peut pas être dans le futur.");
      return false;
    }
    setPeriodError(null);
    return true;
  }

  async function handleStart() {
    if (selectedSources.length === 0) {
      setSelectionError("Sélectionnez au moins un site à scraper.");
      return;
    }
    setSelectionError(null);
    if (!validatePeriod()) return;

    setIsStarting(true);
    try {
      const response = await adminService.startScraping({
        sources: selectedSources,
        period_mode: periodMode,
        ...(periodMode === "custom" ? { start_date: startDate, end_date: endDate } : {}),
      });

      const startedRuns: ScrapingRun[] = [];
      const conflictedLabels: string[] = [];
      for (const result of response.results) {
        if (result.run_id != null && result.status) {
          startedRuns.push({
            id: result.run_id,
            source: result.source,
            status: result.status,
            started_at: new Date().toISOString(),
            finished_at: null,
            period_mode: periodMode,
            requested_start_date: periodMode === "custom" ? startDate : todayIso(),
            requested_end_date: periodMode === "custom" ? endDate : todayIso(),
            pages_processed: 0,
            offers_found: 0,
            offers_created: 0,
            offers_updated: 0,
            offers_unchanged: 0,
            duplicates_found: 0,
            offers_failed: 0,
            offers_out_of_range: 0,
            error_count: 0,
            last_error: null,
            errors_sample: [],
            created_by: 0,
          });
        } else {
          conflictedLabels.push(sources?.find((source) => source.slug === result.source)?.label ?? result.source);
        }
      }

      if (startedRuns.length > 0) {
        // Remplace le suivi d'un run deja termine pour le meme site plutot que
        // de l'empiler indefiniment (relance apres un premier scraping fini).
        setActiveRuns((previous) => [
          ...previous.filter((run) => !startedRuns.some((started) => started.source === run.source)),
          ...startedRuns,
        ]);
      }
      if (conflictedLabels.length > 0) {
        showToast(`Scraping déjà en cours pour : ${conflictedLabels.join(", ")}.`, "error");
      }
    } catch (error) {
      showToast(genericErrorMessage(error), "error");
    } finally {
      setIsStarting(false);
    }
  }

  const allSourcesSelected = sources !== null && sources.length > 0 && selectedSources.length === sources.length;
  const totalHistoryPages = Math.max(1, Math.ceil(historyTotal / HISTORY_PAGE_SIZE));

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <h1 className={styles.title}>Web Scraping</h1>
        <p className={styles.subtitle}>Collecte des offres d&rsquo;emploi depuis les sources externes.</p>
      </div>

      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Démarrer un scraping</h2>

        {sourcesError ? (
          <Alert variant="error">{sourcesError}</Alert>
        ) : sources === null ? (
          <Skeleton height={120} />
        ) : (
          <div className={styles.form}>
            <div className={styles.field}>
              <div className={styles.checklistHeader}>
                <span>Sites à scraper</span>
                <button type="button" className={styles.selectAllLink} onClick={toggleSelectAll}>
                  {allSourcesSelected ? "Tout désélectionner" : "Tout sélectionner"}
                </button>
              </div>
              <div className={styles.checklist}>
                {sources.map((source) => (
                  <Checkbox
                    key={source.slug}
                    id={`scraping-source-${source.slug}`}
                    label={source.label}
                    checked={selectedSources.includes(source.slug)}
                    onChange={() => {
                      toggleSource(source.slug);
                      setSelectionError(null);
                    }}
                  />
                ))}
              </div>
              {selectionError ? <Alert variant="error">{selectionError}</Alert> : null}
            </div>

            <div className={styles.field}>
              <span>Période</span>
              <Tabs
                options={[
                  { value: "today", label: "Aujourd'hui" },
                  { value: "custom", label: "Période personnalisée" },
                ]}
                value={periodMode}
                onChange={(value) => setPeriodMode(value as PeriodMode)}
              />
            </div>

            {periodMode === "custom" ? (
              <div className={styles.dateRow}>
                <label className={styles.field}>
                  <span>Début</span>
                  <Input
                    type="date"
                    value={startDate}
                    max={todayIso()}
                    onChange={(event) => setStartDate(event.target.value)}
                  />
                </label>
                <label className={styles.field}>
                  <span>Fin</span>
                  <Input
                    type="date"
                    value={endDate}
                    max={todayIso()}
                    onChange={(event) => setEndDate(event.target.value)}
                  />
                </label>
              </div>
            ) : null}

            {periodError ? <Alert variant="error">{periodError}</Alert> : null}

            <Button onClick={handleStart} isLoading={isStarting}>
              Démarrer le scraping
            </Button>
          </div>
        )}
      </section>

      {activeRuns.map((run) => (
        <section className={styles.card} key={run.source}>
          <h2 className={styles.cardTitle}>
            Suivi — {sources?.find((source) => source.slug === run.source)?.label ?? run.source}{" "}
            <span className={statusBadgeClass(run.status)}>{STATUS_LABELS[run.status] ?? run.status}</span>
          </h2>
          <div className={styles.grid}>
            <div className={styles.metric}>
              <span className={styles.metricLabel}>Pages</span>
              <span className={styles.metricValue}>{run.pages_processed}</span>
            </div>
            <div className={styles.metric}>
              <span className={styles.metricLabel}>Offres trouvées</span>
              <span className={styles.metricValue}>{run.offers_found}</span>
            </div>
            <div className={styles.metric}>
              <span className={styles.metricLabel}>Nouvelles</span>
              <span className={styles.metricValue}>{run.offers_created}</span>
            </div>
            <div className={styles.metric}>
              <span className={styles.metricLabel}>Mises à jour</span>
              <span className={styles.metricValue}>{run.offers_updated}</span>
            </div>
            <div className={styles.metric}>
              <span className={styles.metricLabel}>Doublons</span>
              <span className={styles.metricValue}>{run.duplicates_found}</span>
            </div>
            <div className={styles.metric}>
              <span className={styles.metricLabel}>Hors période</span>
              <span className={styles.metricValue}>{run.offers_out_of_range}</span>
            </div>
            <div className={styles.metric}>
              <span className={styles.metricLabel}>Erreurs</span>
              <span className={styles.metricValue}>{run.error_count}</span>
            </div>
          </div>
          {run.status === "failed" && run.last_error ? <Alert variant="error">{run.last_error}</Alert> : null}
        </section>
      ))}

      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Notifications</h2>
        {notificationsError ? (
          <Alert variant="error">{notificationsError}</Alert>
        ) : notifications === null ? (
          <Skeleton height={120} />
        ) : notifications.length === 0 ? (
          <p className={styles.subtitle}>Aucune notification pour le moment.</p>
        ) : (
          <>
            <ul className={styles.notificationList}>
              {notifications.map((notification) => (
                <li
                  key={notification.id}
                  className={[
                    styles.notificationItem,
                    notification.is_read ? styles.notificationRead : "",
                  ].filter(Boolean).join(" ")}
                >
                  <div className={styles.notificationBody}>
                    <div className={styles.notificationHeader}>
                      <span
                        className={[styles.notificationLevel, styles[`level_${notification.level}`] ?? ""]
                          .filter(Boolean)
                          .join(" ")}
                      >
                        {NOTIFICATION_LEVEL_LABELS[notification.level] ?? notification.level}
                      </span>
                      <span className={styles.notificationTitle}>{notification.title}</span>
                      <span className={styles.notificationDate}>{formatDate(notification.created_at)}</span>
                    </div>
                    <p className={styles.notificationMessage}>{notification.message}</p>
                  </div>
                  {!notification.is_read ? (
                    <Button
                      variant="secondary"
                      small
                      isLoading={markingReadId === notification.id}
                      onClick={() => handleMarkNotificationRead(notification.id)}
                    >
                      Marquer lu
                    </Button>
                  ) : null}
                </li>
              ))}
            </ul>
            <Pagination
              page={notificationsPage}
              totalPages={Math.max(1, Math.ceil(notificationsTotal / NOTIFICATIONS_PAGE_SIZE))}
              onChange={setNotificationsPage}
            />
          </>
        )}
      </section>

      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Historique</h2>
        {historyError ? (
          <Alert variant="error">{historyError}</Alert>
        ) : history === null ? (
          <Skeleton height={200} />
        ) : history.length === 0 ? (
          <p className={styles.subtitle}>Aucun scraping n&rsquo;a encore été lancé.</p>
        ) : (
          <>
            <div className={styles.tableWrap}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Source</th>
                    <th>Période</th>
                    <th>Statut</th>
                    <th>Nouvelles</th>
                    <th>MàJ</th>
                    <th>Doublons</th>
                    <th>Erreurs</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((run) => (
                    <tr key={run.id}>
                      <td>{formatDate(run.started_at)}</td>
                      <td>{run.source}</td>
                      <td>
                        {run.period_mode === "today"
                          ? "Aujourd'hui"
                          : `${run.requested_start_date ?? "?"} → ${run.requested_end_date ?? "?"}`}
                      </td>
                      <td>
                        <span className={statusBadgeClass(run.status)}>{STATUS_LABELS[run.status] ?? run.status}</span>
                      </td>
                      <td>{run.offers_created}</td>
                      <td>{run.offers_updated}</td>
                      <td>{run.duplicates_found}</td>
                      <td>{run.error_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={historyPage} totalPages={totalHistoryPages} onChange={setHistoryPage} />
          </>
        )}
      </section>
    </Container>
  );
}
