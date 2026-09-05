"use client";

import { useEffect, useState } from "react";
import { Container } from "@/components/layout/Container";
import { Skeleton } from "@/components/ui/Skeleton";
import { Alert } from "@/components/ui/Alert";
import { Tabs } from "@/components/ui/Tabs";
import { RegistrationsChart } from "@/components/admin/RegistrationsChart";
import { useAuth } from "@/hooks/useAuth";
import { adminService } from "@/services/admin";
import { ApiError } from "@/types";
import type { AdminDashboardStats, RegistrationPoint } from "@/types/admin";
import styles from "./page.module.css";

function genericErrorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Une erreur est survenue. Merci de réessayer.";
}

const PERIOD_OPTIONS = [
  { value: "7", label: "7 jours" },
  { value: "30", label: "30 jours" },
  { value: "90", label: "90 jours" },
];

export default function AdminDashboardPage() {
  const { user } = useAuth();
  const [stats, setStats] = useState<AdminDashboardStats | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [periodDays, setPeriodDays] = useState("30");
  const [points, setPoints] = useState<RegistrationPoint[] | null>(null);
  const [chartError, setChartError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    adminService
      .getDashboardStats()
      .then((result) => {
        if (!cancelled) setStats(result);
      })
      .catch((error) => {
        if (!cancelled) setLoadError(genericErrorMessage(error));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    // Refetch conserve l'ancienne courbe a l'ecran (pas de skeleton, pas de
    // saut de mise en page) le temps que la nouvelle periode arrive.
    adminService
      .getRegistrations(Number(periodDays))
      .then((result) => {
        if (!cancelled) {
          setPoints(result.points);
          setChartError(null);
        }
      })
      .catch((error) => {
        if (!cancelled) setChartError(genericErrorMessage(error));
      });
    return () => {
      cancelled = true;
    };
  }, [periodDays]);

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <h1 className={styles.title}>Dashboard</h1>
        <p className={styles.subtitle}>Bienvenue{user ? `, ${user.full_name}` : ""}.</p>
      </div>

      {loadError ? (
        <Alert variant="error">{loadError}</Alert>
      ) : (
        <div className={styles.grid}>
          <div className={styles.card}>
            <span className={styles.cardLabel}>Utilisateurs</span>
            {stats ? <span className={styles.cardValue}>{stats.total_users}</span> : <Skeleton height={36} width={60} />}
          </div>
          <div className={styles.card}>
            <span className={styles.cardLabel}>Administrateurs</span>
            {stats ? <span className={styles.cardValue}>{stats.total_admins}</span> : <Skeleton height={36} width={60} />}
          </div>
        </div>
      )}

      <div className={styles.chartSection}>
        <div className={styles.filterRow}>
          <Tabs options={PERIOD_OPTIONS} value={periodDays} onChange={setPeriodDays} />
        </div>

        {chartError ? (
          <Alert variant="error">{chartError}</Alert>
        ) : points === null ? (
          <Skeleton height={240} />
        ) : (
          <RegistrationsChart points={points} />
        )}
      </div>
    </Container>
  );
}
