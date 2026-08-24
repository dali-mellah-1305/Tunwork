"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Container } from "@/components/layout/Container";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { FormField } from "@/components/ui/FormField";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { CvCard } from "@/components/dashboard/CvCard";
import { EmptyState } from "@/components/dashboard/EmptyState";
import { cvService } from "@/services/cv";
import { useToast } from "@/hooks/useToast";
import { ApiError } from "@/types";
import type { CvListItem } from "@/types/cv";
import styles from "./page.module.css";

function genericErrorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Une erreur est survenue. Merci de réessayer.";
}

export default function DashboardPage() {
  const { showToast } = useToast();

  const [cvs, setCvs] = useState<CvListItem[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [renamingCv, setRenamingCv] = useState<CvListItem | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [isRenaming, setIsRenaming] = useState(false);

  const [deletingCv, setDeletingCv] = useState<CvListItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  // Verrou synchrone contre les doubles soumissions (dupliquer/supprimer).
  // `isDeleting` seul ne suffit pas : deux clics rapprochés peuvent tous les
  // deux s'executer avant que React n'ait re-rendu le bouton `disabled`, ce
  // qui envoyait deux DELETE pour le meme CV (le premier reussit, le second
  // recoit 404 "CV introuvable" - la suppression avait pourtant fonctionne).
  // Une `ref` est lue/ecrite de façon synchrone, sans attendre de re-rendu.
  const pendingCvActionsRef = useRef<Set<number>>(new Set());

  const loadCvs = useCallback(async () => {
    try {
      const list = await cvService.list();
      setCvs(list);
      setLoadError(null);
    } catch (error) {
      setLoadError(genericErrorMessage(error));
    }
  }, []);

  useEffect(() => {
    loadCvs();
  }, [loadCvs]);

  async function handleDuplicate(cv: CvListItem) {
    if (pendingCvActionsRef.current.has(cv.id)) return;
    pendingCvActionsRef.current.add(cv.id);
    try {
      await cvService.duplicate(cv.id);
      showToast(`« ${cv.name} » a été dupliqué.`, "success");
      loadCvs();
    } catch (error) {
      // Un 404 signifie que la carte affichee ne correspond plus a un CV
      // existant (deja supprime entre-temps) : rafraichir la liste la fait
      // disparaitre, ce qui est plus clair qu'une erreur generique sur une
      // carte que l'utilisateur ne peut de toute facon plus dupliquer.
      if (error instanceof ApiError && error.status === 404) {
        showToast("Ce CV n'existe plus.", "error");
        loadCvs();
      } else {
        showToast(genericErrorMessage(error), "error");
      }
    } finally {
      pendingCvActionsRef.current.delete(cv.id);
    }
  }

  function openRename(cv: CvListItem) {
    setRenamingCv(cv);
    setRenameValue(cv.name);
  }

  async function handleRenameSubmit() {
    if (!renamingCv || renameValue.trim().length === 0) return;
    setIsRenaming(true);
    try {
      await cvService.update(renamingCv.id, { name: renameValue.trim() });
      setRenamingCv(null);
      loadCvs();
    } catch (error) {
      showToast(genericErrorMessage(error), "error");
    } finally {
      setIsRenaming(false);
    }
  }

  async function handleDeleteConfirm() {
    if (!deletingCv || pendingCvActionsRef.current.has(deletingCv.id)) return;
    pendingCvActionsRef.current.add(deletingCv.id);
    setIsDeleting(true);
    try {
      await cvService.remove(deletingCv.id);
      setDeletingCv(null);
      showToast(`« ${deletingCv.name} » a été supprimé.`, "success");
      loadCvs();
    } catch (error) {
      // Un 404 sur une suppression signifie que le CV n'existe deja plus :
      // c'est exactement le resultat voulu, pas un echec. Sans ce filtre, une
      // requete redondante (ex. clic repete avant que le bouton ne se
      // desactive visuellement) affiche une erreur alarmante alors que la
      // suppression a deja reussi - c'est precisement ce qui s'est produit en
      // usage reel malgre le verrou synchrone ci-dessus.
      if (error instanceof ApiError && error.status === 404) {
        setDeletingCv(null);
        loadCvs();
      } else {
        showToast(genericErrorMessage(error), "error");
      }
    } finally {
      pendingCvActionsRef.current.delete(deletingCv.id);
      setIsDeleting(false);
    }
  }

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <h1 className={styles.title}>Mes CV</h1>
        <p className={styles.subtitle}>Créez, modifiez et organisez vos CV adaptés à chaque candidature.</p>
      </div>

      {loadError ? (
        <EmptyState
          title="Impossible de charger vos CV"
          description={loadError}
          action={
            <Button variant="secondary" onClick={loadCvs}>
              Réessayer
            </Button>
          }
        />
      ) : cvs === null ? (
        <div className={styles.grid}>
          {[0, 1, 2].map((index) => (
            <div key={index} className={styles.skeletonCard}>
              <Skeleton height={20} width="60%" />
              <Skeleton height={16} />
              <Skeleton height={14} width="40%" />
            </div>
          ))}
        </div>
      ) : cvs.length === 0 ? (
        <EmptyState
          title="Vous n'avez pas encore de CV"
          description="Utilisez les actions de la barre latérale pour créer votre premier CV, le générer avec l'IA, ou importer un CV existant pour préremplir votre profil."
        />
      ) : (
        <div className={styles.grid}>
          {cvs.map((cv) => (
            <CvCard
              key={cv.id}
              cv={cv}
              onRename={openRename}
              onDuplicate={handleDuplicate}
              onDelete={setDeletingCv}
            />
          ))}
        </div>
      )}

      <Modal
        isOpen={renamingCv !== null}
        onClose={() => setRenamingCv(null)}
        title="Renommer le CV"
        footer={
          <>
            <Button variant="secondary" onClick={() => setRenamingCv(null)}>
              Annuler
            </Button>
            <Button onClick={handleRenameSubmit} isLoading={isRenaming} disabled={renameValue.trim().length === 0}>
              Enregistrer
            </Button>
          </>
        }
      >
        <FormField label="Nom du CV" htmlFor="cv-rename-input">
          <Input
            id="cv-rename-input"
            value={renameValue}
            onChange={(event) => setRenameValue(event.target.value)}
            autoFocus
          />
        </FormField>
      </Modal>

      <Modal
        isOpen={deletingCv !== null}
        onClose={() => setDeletingCv(null)}
        title="Supprimer le CV"
        footer={
          <>
            <Button variant="secondary" onClick={() => setDeletingCv(null)}>
              Annuler
            </Button>
            <Button onClick={handleDeleteConfirm} isLoading={isDeleting} className={styles.dangerButton}>
              Supprimer définitivement
            </Button>
          </>
        }
      >
        <p>
          Voulez-vous vraiment supprimer « {deletingCv?.name} » ? Cette action est irréversible et supprimera
          toutes les sections associées.
        </p>
      </Modal>
    </Container>
  );
}
