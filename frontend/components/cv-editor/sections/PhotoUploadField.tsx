"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/hooks/useToast";
import { cvService } from "@/services/cv";
import { ApiError } from "@/types";
import styles from "./PhotoUploadField.module.css";

const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_SIZE_MB = 5;

interface PhotoUploadFieldProps {
  cvId: number;
  photoUrl: string | null;
  onChange: (photoUrl: string | null) => void;
}

export function PhotoUploadField({ cvId, photoUrl, onChange }: PhotoUploadFieldProps) {
  const [isUploading, setIsUploading] = useState(false);
  const [isRemoving, setIsRemoving] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const { showToast } = useToast();

  async function handleFileSelected(file: File) {
    if (!ACCEPTED_TYPES.includes(file.type)) {
      showToast("Format non pris en charge (JPEG, PNG ou WEBP uniquement).", "error");
      return;
    }
    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      showToast(`La photo ne doit pas dépasser ${MAX_SIZE_MB} Mo.`, "error");
      return;
    }

    setIsUploading(true);
    try {
      const url = await cvService.uploadPhoto(cvId, file);
      onChange(url);
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "Échec de l'envoi de la photo.", "error");
    } finally {
      setIsUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  async function handleRemove() {
    setIsRemoving(true);
    try {
      await cvService.deletePhoto(cvId);
      onChange(null);
    } catch (error) {
      showToast(error instanceof ApiError ? error.message : "Échec de la suppression de la photo.", "error");
    } finally {
      setIsRemoving(false);
    }
  }

  return (
    <div className={styles.root}>
      <div className={styles.preview}>
        {isUploading ? (
          <Spinner size={24} />
        ) : photoUrl ? (
          // Photo fournie par le candidat, servie par le backend (dimensions non maitrisees a priori).
          // eslint-disable-next-line @next/next/no-img-element
          <img src={photoUrl} alt="Photo de profil" className={styles.image} />
        ) : (
          <span className={styles.placeholder} aria-hidden="true">
            👤
          </span>
        )}
      </div>

      <div className={styles.actions}>
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPTED_TYPES.join(",")}
          className={styles.hiddenInput}
          aria-label="Choisir une photo de profil"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) handleFileSelected(file);
          }}
        />
        <Button
          type="button"
          variant="secondary"
          small
          isLoading={isUploading}
          onClick={() => inputRef.current?.click()}
        >
          {photoUrl ? "Changer la photo" : "Ajouter une photo"}
        </Button>
        {photoUrl ? (
          <Button type="button" variant="ghost" small onClick={handleRemove} isLoading={isRemoving}>
            Retirer
          </Button>
        ) : null}
      </div>
      <p className={styles.hint}>JPEG, PNG ou WEBP, {MAX_SIZE_MB} Mo maximum.</p>
    </div>
  );
}
