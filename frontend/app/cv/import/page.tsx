"use client";

import { useState } from "react";
import { Container } from "@/components/layout/Container";
import { ImportDropzone } from "@/components/cv-import/ImportDropzone";
import { ImportSummary } from "@/components/cv-import/ImportSummary";
import { useToast } from "@/hooks/useToast";
import { cvService } from "@/services/cv";
import { ApiError } from "@/types";
import type { CvImportDraft } from "@/types/cvImport";
import { quotaToastMessage } from "@/utils/quotaMessage";
import styles from "./page.module.css";

export default function ImportCvPage() {
  const { showToast } = useToast();
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [draft, setDraft] = useState<CvImportDraft | null>(null);

  async function handleFileSelected(file: File) {
    setIsUploading(true);
    setUploadError(null);
    try {
      const result = await cvService.importCv(file);
      setDraft(result);
      // Uniquement quand l'IA a reellement structure le CV (un essai a ete
      // consomme) - la degradation gracieuse (IA non configuree/texte trop
      // long) ne consomme rien et n'a donc rien a annoncer ici.
      if (result.ai_structured && result.quota) {
        showToast(quotaToastMessage(result.quota), "success");
      }
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "Échec de l'analyse du fichier.";
      setUploadError(message);
      showToast(message, "error");
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <h1 className={styles.title}>Importer mon ancien CV</h1>
        <p className={styles.description}>
          Déposez un CV existant (PDF, DOC, DOCX, PNG, JPG ou JPEG) : nous en extrayons les informations pour
          préremplir votre profil, y compris pour un CV scanné ou photographié grâce à la reconnaissance de texte. Rien
          n&rsquo;est jamais considéré comme définitif — vous pourrez corriger chaque information avant de continuer.
        </p>
        <p className={styles.privacy}>
          🔒 Le fichier n&rsquo;est jamais conservé : il est analysé puis supprimé à la fin du traitement. Le texte
          extrait, ainsi que l&rsquo;image des pages scannées ou photographiées, est transmis à notre fournisseur
          d&rsquo;IA pour lire et structurer votre CV. Le résultat de l&rsquo;analyse est effacé automatiquement après
          24 heures, sauf ce que vous enregistrez dans votre CV.
        </p>
      </div>

      {draft ? (
        <ImportSummary draft={draft} onStartOver={() => setDraft(null)} />
      ) : (
        <ImportDropzone onFileSelected={handleFileSelected} isUploading={isUploading} error={uploadError} />
      )}
    </Container>
  );
}
