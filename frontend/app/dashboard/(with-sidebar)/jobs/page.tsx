"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Container } from "@/components/layout/Container";
import { Tabs } from "@/components/ui/Tabs";
import { Select } from "@/components/ui/Select";
import { Skeleton } from "@/components/ui/Skeleton";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/dashboard/EmptyState";
import { RecommendedJobCard } from "@/components/dashboard/RecommendedJobCard";
import { cvService } from "@/services/cv";
import { jobsService } from "@/services/jobs";
import { ApiError } from "@/types";
import type { CvListItem } from "@/types/cv";
import type { RecommendedJob } from "@/types/jobs";
import { getMatchLevel, type MatchLevel } from "@/utils/jobMatch";
import styles from "./page.module.css";

type LevelFilter = "all" | MatchLevel;

const LEVEL_FILTER_OPTIONS: { value: LevelFilter; label: string }[] = [
  { value: "all", label: "Toutes" },
  { value: "excellent", label: "Excellent match" },
  { value: "very-good", label: "Très bon match" },
  { value: "good", label: "Bon match" },
];

function genericErrorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Une erreur est survenue. Merci de réessayer.";
}

function SkeletonCard() {
  return (
    <div className={styles.skeletonCard}>
      <Skeleton height={20} width="70%" />
      <Skeleton height={14} width="40%" />
      <Skeleton height={54} />
      <Skeleton height={30} width="50%" />
    </div>
  );
}

export default function RecommendedJobsPage() {
  const [cvs, setCvs] = useState<CvListItem[] | null>(null);
  const [cvLoadError, setCvLoadError] = useState<string | null>(null);
  const [selectedCvId, setSelectedCvId] = useState<number | null>(null);

  const [jobs, setJobs] = useState<RecommendedJob[] | null>(null);
  const [jobsLoadError, setJobsLoadError] = useState<string | null>(null);
  const [isLoadingJobs, setIsLoadingJobs] = useState(false);

  const [levelFilter, setLevelFilter] = useState<LevelFilter>("all");
  const [minScore, setMinScore] = useState(0);

  useEffect(() => {
    let cancelled = false;
    cvService
      .list()
      .then((list) => {
        if (cancelled) return;
        setCvs(list);
        if (list.length > 0) {
          const mostRecent = [...list].sort(
            (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
          )[0];
          setSelectedCvId(mostRecent.id);
        }
      })
      .catch((error) => {
        if (!cancelled) setCvLoadError(genericErrorMessage(error));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (selectedCvId === null) return;
    let cancelled = false;
    setIsLoadingJobs(true);
    setJobsLoadError(null);
    jobsService
      .getRecommended(selectedCvId)
      .then((result) => {
        if (!cancelled) setJobs(result);
      })
      .catch((error) => {
        if (!cancelled) setJobsLoadError(genericErrorMessage(error));
      })
      .finally(() => {
        if (!cancelled) setIsLoadingJobs(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedCvId]);

  const filteredJobs = useMemo(() => {
    if (!jobs) return [];
    return jobs.filter((job) => {
      if (job.score < minScore) return false;
      if (levelFilter !== "all" && getMatchLevel(job.score).level !== levelFilter) return false;
      return true;
    });
  }, [jobs, levelFilter, minScore]);

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <div>
          <h1 className={styles.title}>Offres recommandées</h1>
          <p className={styles.subtitle}>
            Les offres les plus compatibles avec votre profil, calculées à partir de votre CV.
          </p>
        </div>
        {cvs && cvs.length > 1 ? (
          <label className={styles.cvPicker}>
            <span>CV utilisé</span>
            <Select
              value={selectedCvId ?? undefined}
              onChange={(event) => setSelectedCvId(Number(event.target.value))}
            >
              {cvs.map((cv) => (
                <option key={cv.id} value={cv.id}>
                  {cv.name}
                </option>
              ))}
            </Select>
          </label>
        ) : null}
      </div>

      {cvLoadError ? (
        <EmptyState
          title="Impossible de charger vos CV"
          description={cvLoadError}
          action={
            <Button variant="secondary" onClick={() => window.location.reload()}>
              Réessayer
            </Button>
          }
        />
      ) : cvs === null ? (
        <div className={styles.grid}>
          {[0, 1, 2].map((index) => (
            <SkeletonCard key={index} />
          ))}
        </div>
      ) : cvs.length === 0 ? (
        <EmptyState
          title="Ajoutez ou complétez votre CV pour obtenir des recommandations personnalisées."
          description="Créez un CV ou importez-en un existant : les offres recommandées sont calculées à partir de votre profil."
          action={
            <div className={styles.emptyActions}>
              <Link href="/dashboard">
                <Button>+ Créer un nouveau CV</Button>
              </Link>
              <Link href="/cv/import">
                <Button variant="secondary">Importer mon ancien CV</Button>
              </Link>
            </div>
          }
        />
      ) : (
        <>
          <div className={styles.filters}>
            <Tabs
              options={LEVEL_FILTER_OPTIONS}
              value={levelFilter}
              onChange={(value) => setLevelFilter(value as LevelFilter)}
            />
            <label className={styles.scoreFilter}>
              Score minimum : {minScore}%
              <input
                type="range"
                min={0}
                max={100}
                step={5}
                value={minScore}
                onChange={(event) => setMinScore(Number(event.target.value))}
                className={styles.scoreSlider}
              />
            </label>
          </div>

          {jobsLoadError ? (
            <Alert variant="error">{jobsLoadError}</Alert>
          ) : isLoadingJobs || jobs === null ? (
            <div className={styles.grid}>
              {[0, 1, 2, 3].map((index) => (
                <SkeletonCard key={index} />
              ))}
            </div>
          ) : filteredJobs.length === 0 ? (
            <EmptyState
              title="Aucune offre suffisamment compatible avec votre profil pour le moment."
              description="Essayez d'élargir les filtres ci-dessus, ou complétez votre CV avec plus de compétences et d'expériences."
            />
          ) : (
            <div className={styles.grid}>
              {filteredJobs.map((job) => (
                <RecommendedJobCard key={`${job.job_url || job.job_title}-${job.company}`} job={job} />
              ))}
            </div>
          )}
        </>
      )}
    </Container>
  );
}
