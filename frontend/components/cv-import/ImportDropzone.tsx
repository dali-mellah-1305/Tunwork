"use client";

import { useEffect, useRef, useState, type DragEvent } from "react";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import styles from "./ImportDropzone.module.css";

const ACCEPTED_TYPES = [
  "application/pdf",
  "application/msword",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "image/png",
  "image/jpeg",
  "image/jpg",
];
const ACCEPTED_EXTENSIONS = [".pdf", ".doc", ".docx", ".png", ".jpg", ".jpeg"];
// Doit rester egal a MAX_IMPORT_FILE_SIZE_MB (backend/app/core/config.py) : le
// backend reste l'autorite (413) ; cette valeur n'est qu'un controle de confort.
const MAX_SIZE_MB = 10;

const UNSUPPORTED_FORMAT_MESSAGE =
  "Format de fichier non supporté. Formats acceptés : PDF, DOC, DOCX, PNG, JPG et JPEG.";

// Sequence simulee cote client : le job d'import ne remonte que son statut
// (queued/running/done), pas d'etape detaillee, et l'attente peut atteindre
// deux minutes en cas d'OCR + structuration IA. Des etapes qui avancent
// donnent un retour honnete sans necessiter un canal SSE/WebSocket dedie.
// Le dernier libelle reste affiche indefiniment si l'appel prend plus longtemps
// que prevu, plutot que de boucler ou de sembler bloque.
const PROGRESS_STEPS = [
  { atMs: 0, label: "Lecture du document…" },
  { atMs: 2500, label: "Extraction du contenu…" },
  { atMs: 8000, label: "Analyse des sections du CV…" },
  { atMs: 16000, label: "Structuration des informations…" },
  { atMs: 30000, label: "Préparation du formulaire…" },
];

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

function useSimulatedProgress(active: boolean): string {
  const [stepIndex, setStepIndex] = useState(0);

  useEffect(() => {
    if (!active) {
      setStepIndex(0);
      return;
    }
    const timers = PROGRESS_STEPS.slice(1).map((step, index) =>
      setTimeout(() => setStepIndex(index + 1), step.atMs)
    );
    return () => timers.forEach(clearTimeout);
  }, [active]);

  return PROGRESS_STEPS[stepIndex].label;
}

export function ImportDropzone({ onFileSelected, isUploading, error }: ImportDropzoneProps) {
  const [isDragActive, setIsDragActive] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const progressLabel = useSimulatedProgress(isUploading);

  function handleFile(file: File) {
    // `isAcceptedFile` accepte un type MIME connu OU une extension connue :
    // certains navigateurs envoient un MIME vide/generique (`""`,
    // `application/octet-stream`) ou `image/jpg` au lieu de `image/jpeg`.
    // Le backend applique la meme tolerance (Content-Type puis extension),
    // donc le frontend ne doit pas etre plus strict (cf. `validateFile`
    // qui ne testait que le MIME et rejetait a tort ces fichiers valides).
    if (!isAcceptedFile(file)) {
      setLocalError(UNSUPPORTED_FORMAT_MESSAGE);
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
            <p className={styles.text} role="status" aria-live="polite">
              {progressLabel}
            </p>
            <p className={styles.hint}>
              L&rsquo;analyse d&rsquo;un CV prend jusqu&rsquo;à deux minutes (quelques secondes pour un PDF
              texte ou un document Word). Ne fermez pas cette page.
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

      <p className={styles.hint}>Formats acceptés : PDF, DOC, DOCX, PNG, JPG, JPEG — {MAX_SIZE_MB} Mo maximum.</p>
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
