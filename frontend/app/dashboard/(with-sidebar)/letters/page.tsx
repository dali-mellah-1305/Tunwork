"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Container } from "@/components/layout/Container";
import { EmptyState } from "@/components/dashboard/EmptyState";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useToast } from "@/hooks/useToast";
import { coverLettersService } from "@/services/coverLetters";
import { ApiError } from "@/types";
import type { CoverLetterListItem } from "@/types/coverLetter";
import {
  LETTER_LANGUAGE_OPTIONS,
  LETTER_TYPE_OPTIONS,
  LETTERS_PATH,
  NEW_LETTER_PATH,
  optionLabel,
} from "@/utils/coverLetter";
import { genericErrorMessage } from "@/utils/errorMessage";
import cardStyles from "@/components/cover-letter/CoverLetter.module.css";
import styles from "./page.module.css";

function formatUpdatedAt(value: string): string {
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

export default function CoverLettersPage() {
  const { showToast } = useToast();
  const [letters, setLetters] = useState<CoverLetterListItem[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<CoverLetterListItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const deleteLockRef = useRef(false);

  const load = useCallback(async () => {
    try {
      setLetters(await coverLettersService.list());
      setLoadError(null);
    } catch (error) {
      setLoadError(genericErrorMessage(error));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function confirmDelete() {
    if (!deleting || deleteLockRef.current) return;
    deleteLockRef.current = true;
    setIsDeleting(true);
    try {
      await coverLettersService.remove(deleting.id);
      showToast("La lettre a été supprimée.", "success");
      setDeleting(null);
      await load();
    } catch (error) {
      // 404 : la lettre n'existe deja plus, c'est le resultat voulu.
      if (error instanceof ApiError && error.status === 404) {
        setDeleting(null);
        await load();
      } else {
        showToast(genericErrorMessage(error), "error");
      }
    } finally {
      deleteLockRef.current = false;
      setIsDeleting(false);
    }
  }

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <div>
          <h1 className={styles.title}>
            Lettres de <span className="italic-serif">motivation</span>
          </h1>
          <p className={styles.subtitle}>
            Retrouvez, modifiez et exportez les lettres générées pour vos candidatures.
          </p>
        </div>
        <Link href={NEW_LETTER_PATH}>
          <Button>+ Nouvelle lettre</Button>
        </Link>
      </div>

      {loadError ? (
        <EmptyState
          title="Impossible de charger vos lettres"
          description={loadError}
          action={
            <Button variant="secondary" onClick={() => void load()}>
              Réessayer
            </Button>
          }
        />
      ) : letters === null ? (
        <div className={cardStyles.letterGrid} aria-busy="true">
          {[0, 1, 2].map((index) => (
            <div key={index} className={styles.skeletonCard}>
              <Skeleton height={20} width="70%" />
              <Skeleton height={14} width="40%" />
              <Skeleton height={14} width="55%" />
            </div>
          ))}
        </div>
      ) : letters.length === 0 ? (
        <EmptyState
          title="Aucune lettre pour l'instant"
          description="Générez votre première lettre de motivation depuis une offre d'emploi, ou rédigez une candidature spontanée."
          action={
            <Link href={NEW_LETTER_PATH}>
              <Button>Générer une lettre avec l&rsquo;IA</Button>
            </Link>
          }
        />
      ) : (
        <ul className={cardStyles.letterGrid} style={{ listStyle: "none", margin: 0, padding: 0 }}>
          {letters.map((letter) => (
            <li key={letter.id} className={cardStyles.letterCard}>
              <h2 className={cardStyles.letterCardTitle}>{letter.job_title}</h2>
              {letter.company_name ? <p className={cardStyles.jobCompany}>{letter.company_name}</p> : null}
              <ul className={cardStyles.chips}>
                <li className={cardStyles.chip}>{optionLabel(LETTER_TYPE_OPTIONS, letter.letter_type)}</li>
                <li className={cardStyles.chip}>{optionLabel(LETTER_LANGUAGE_OPTIONS, letter.language)}</li>
              </ul>
              <p className={cardStyles.note}>Modifiée le {formatUpdatedAt(letter.updated_at)}</p>
              <div className={cardStyles.letterCardActions}>
                <Link href={`${LETTERS_PATH}/${letter.id}`}>
                  <Button small>Ouvrir</Button>
                </Link>
                <Button
                  small
                  variant="ghost"
                  aria-label={`Supprimer la lettre pour ${letter.job_title}`}
                  onClick={() => setDeleting(letter)}
                >
                  Supprimer
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <Modal
        isOpen={deleting !== null}
        onClose={() => setDeleting(null)}
        title="Supprimer cette lettre ?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setDeleting(null)}>
              Annuler
            </Button>
            <Button className={styles.dangerButton} onClick={() => void confirmDelete()} isLoading={isDeleting}>
              Supprimer
            </Button>
          </>
        }
      >
        <p>
          La lettre pour « {deleting?.job_title} » sera définitivement supprimée. Les fichiers déjà téléchargés ne sont
          pas affectés.
        </p>
      </Modal>
    </Container>
  );
}
