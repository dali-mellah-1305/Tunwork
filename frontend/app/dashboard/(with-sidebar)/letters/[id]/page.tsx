"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { notFound, useParams } from "next/navigation";
import { Container } from "@/components/layout/Container";
import { CoverLetterWizard } from "@/components/cover-letter/CoverLetterWizard";
import { EmptyState } from "@/components/dashboard/EmptyState";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { coverLettersService } from "@/services/coverLetters";
import { ApiError } from "@/types";
import type { CoverLetter } from "@/types/coverLetter";
import { LETTERS_PATH } from "@/utils/coverLetter";
import { genericErrorMessage } from "@/utils/errorMessage";
import styles from "../page.module.css";

export default function CoverLetterDetailPage() {
  const params = useParams<{ id: string }>();
  const letterId = Number(params.id);
  const isValidId = Number.isInteger(letterId) && letterId > 0;

  const [letter, setLetter] = useState<CoverLetter | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notFoundLetter, setNotFoundLetter] = useState(false);

  useEffect(() => {
    if (!isValidId) return;
    let cancelled = false;
    coverLettersService
      .get(letterId)
      .then((result) => {
        if (!cancelled) setLetter(result);
      })
      .catch((caught) => {
        if (cancelled) return;
        if (caught instanceof ApiError && caught.status === 404) setNotFoundLetter(true);
        else setError(genericErrorMessage(caught));
      });
    return () => {
      cancelled = true;
    };
  }, [isValidId, letterId]);

  if (!isValidId) notFound();

  return (
    <Container className={[styles.page, styles.narrow].join(" ")}>
      <div className={styles.header}>
        <div>
          <h1 className={styles.title}>
            Lettre de <span className="italic-serif">motivation</span>
          </h1>
          <p className={styles.subtitle}>Relisez, retouchez et exportez votre lettre.</p>
        </div>
      </div>

      {notFoundLetter ? (
        <EmptyState
          title="Lettre introuvable"
          description="Cette lettre n'existe plus ou n'est pas accessible avec votre compte."
          action={
            <Link href={LETTERS_PATH}>
              <Button variant="secondary">Mes lettres</Button>
            </Link>
          }
        />
      ) : error ? (
        <EmptyState
          title="Impossible de charger la lettre"
          description={error}
          action={
            <Button variant="secondary" onClick={() => window.location.reload()}>
              Réessayer
            </Button>
          }
        />
      ) : letter === null ? (
        <div className={styles.skeletonCard} aria-busy="true">
          <Skeleton height={24} width="40%" />
          <Skeleton height={16} />
          <Skeleton height={200} radius="md" />
        </div>
      ) : (
        <CoverLetterWizard initialLetter={letter} />
      )}
    </Container>
  );
}
