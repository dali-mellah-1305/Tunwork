import { Button } from "@/components/ui/Button";
import type { CoverLetter, LetterContentPayload, LetterExportFormat } from "@/types/coverLetter";
import { LETTERS_PATH } from "@/utils/coverLetter";
import Link from "next/link";
import { LetterPreview } from "./LetterPreview";
import styles from "./CoverLetter.module.css";

interface ExportStepProps {
  letter: CoverLetter;
  content: LetterContentPayload;
  exporting: LetterExportFormat | null;
  isCopying: boolean;
  onExport: (format: LetterExportFormat) => void;
  onCopy: () => void;
  onBack: () => void;
}

export function ExportStep({ letter, content, exporting, isCopying, onExport, onCopy, onBack }: ExportStepProps) {
  const isBusy = exporting !== null || isCopying;

  return (
    <section className={styles.card} aria-labelledby="letter-step-export" aria-busy={isBusy}>
      <h2 id="letter-step-export" className={styles.cardTitle}>
        Exportation
      </h2>
      <p className={styles.cardIntro}>
        Les fichiers contiennent la dernière version de votre lettre, au format A4 ; le Word reste modifiable.
      </p>

      <LetterPreview letter={letter} content={content} />

      <div className={styles.exportButtons}>
        <Button onClick={() => onExport("pdf")} isLoading={exporting === "pdf"} disabled={isBusy}>
          Télécharger en PDF
        </Button>
        <Button variant="secondary" onClick={() => onExport("docx")} isLoading={exporting === "docx"} disabled={isBusy}>
          Télécharger en Word (.docx)
        </Button>
        <Button variant="secondary" onClick={onCopy} isLoading={isCopying} disabled={isBusy}>
          Copier la lettre
        </Button>
      </div>

      {letter.job_source_url ? (
        <p className={styles.note}>
          Cette lettre se joint à votre candidature sur le site de l&rsquo;offre :{" "}
          <a href={letter.job_source_url} className={styles.textLink} target="_blank" rel="noopener noreferrer">
            Postuler sur le site de l&rsquo;offre (nouvel onglet)
          </a>
        </p>
      ) : null}

      <div className={styles.actions}>
        <Button variant="secondary" onClick={onBack} disabled={isBusy}>
          Retour à l&rsquo;édition
        </Button>
        <Link href={LETTERS_PATH} className={styles.textLink}>
          Mes lettres enregistrées
        </Link>
      </div>
    </section>
  );
}
