"use client";

import { useRef, useState, type DragEvent } from "react";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { validateFile } from "@/utils/cvValidation";
import styles from "./ImportDropzone.module.css";

const ACCEPTED_TYPES = [
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "image/png",
  "image/jpeg",
];
const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".png", ".jpg", ".jpeg"];
const MAX_SIZE_MB = 10;

interface ImportDropzoneProps {
  onFileSelected: (file: File) => void;
  isUploading: boolean;
  error: string | null;
}

function isAcceptedFile(file: File): boolean {
  if (ACCEPTED_TYPES.includes(file.type)) return true;
  const lower = file.name.toLowerCase();
  return ACCEPTED_EXTENSIONS.some((extension) => lower.endsWith(extension));
}

export function ImportDropzone({ onFileSelected, isUploading, error }: ImportDropzoneProps) {
  const [isDragActive, setIsDragActive] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  function handleFile(file: File) {
    if (!isAcceptedFile(file)) {
      setLocalError(
        "Format de fichier non supporté. Formats acceptés : PDF, PNG, JPG, JPEG et DOCX."
      );
      return;
    }
    const validationError = validateFile(file, { acceptedTypes: ACCEPTED_TYPES, maxSizeMb: MAX_SIZE_MB });
    if (validationError && !isAcceptedFile(file)) {
      setLocalError(validationError);
      return;
    }
    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      setLocalError(`Le fichier ne doit pas dépasser ${MAX_SIZE_MB} Mo.`);
      return;
    }
    setLocalError(null);
    onFileSelected(file);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragActive(false);
    const file = event.dataTransfer.files?.[0];
    if (file) handleFile(file);
  }

  const displayError = localError ?? error;

  return (
    <div className={styles.wrapper}>
      <div
        className={[styles.dropzone, isDragActive ? styles.active : ""].filter(Boolean).join(" ")}
        onDragOver={(event) => {
          event.preventDefault();
          setIsDragActive(true);
        }}
        onDragLeave={() => setIsDragActive(false)}
        onDrop={handleDrop}
        role="button"
        tabIndex={0}
        aria-label="Zone de dépôt du fichier CV, ou appuyer sur Entrée pour choisir un fichier"
        onClick={() => !isUploading && inputRef.current?.click()}
        onKeyDown={(event) => {
          if ((event.key === "Enter" || event.key === " ") && !isUploading) {
            event.preventDefault();
            inputRef.current?.click();
          }
        }}
      >
        <input
          ref={inputRef}
          type="file"
          accept={[...ACCEPTED_TYPES, ...ACCEPTED_EXTENSIONS].join(",")}
          className={styles.hiddenInput}
          aria-hidden="true"
          tabIndex={-1}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) handleFile(file);
            event.target.value = "";
          }}
        />

        {isUploading ? (
          <>
            <Spinner size={28} />
            <p className={styles.text}>Analyse de votre CV en cours…</p>
            <p className={styles.hint}>
              Extraction des informations du document. Cette opération peut prendre quelques instants,
              notamment pour un CV scanné ou photographié.
            </p>
          </>
        ) : (
          <>
            <span className={styles.icon} aria-hidden="true">
              📄
            </span>
            <p className={styles.text}>Glissez-déposez votre CV ici, ou</p>
            <Button
              type="button"
              variant="secondary"
              onClick={(event) => {
                event.stopPropagation();
                inputRef.current?.click();
              }}
            >
              Choisir un fichier
            </Button>
          </>
        )}
      </div>

      <p className={styles.hint}>Formats acceptés : PDF, PNG, JPG, JPEG, DOCX — {MAX_SIZE_MB} Mo maximum.</p>
      {displayError ? (
        <div className={styles.error} role="alert">
          <span className={styles.errorIcon} aria-hidden="true">
            ⚠
          </span>
          <span>{displayError}</span>
        </div>
      ) : null}
    </div>
  );
}
