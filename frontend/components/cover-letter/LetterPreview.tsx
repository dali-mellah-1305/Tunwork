import type { CoverLetter, LetterContentPayload } from "@/types/coverLetter";
import { formatLetterDate, paragraphsOf, senderLines } from "@/utils/coverLetter";
import styles from "./CoverLetter.module.css";

interface LetterPreviewProps {
  letter: Pick<CoverLetter, "language" | "sender" | "company_name" | "company_location">;
  content: LetterContentPayload;
}

/** Apercu "feuille A4" : meme structure que les fichiers exportes (coordonnees, destinataire, date, objet, corps, signature). */
export function LetterPreview({ letter, content }: LetterPreviewProps) {
  const sender = senderLines(letter.sender);
  const recipient = [letter.company_name, letter.company_location].filter((line): line is string => Boolean(line));
  const subjectLabel = letter.language === "fr" ? "Objet :" : "Subject:";

  return (
    <div className={styles.previewWrap}>
      <article className={styles.paper} aria-label="Aperçu de la lettre">
        {sender.length > 0 ? (
          <p className={styles.paperSender}>
            <strong>{sender[0]}</strong>
            {sender.slice(1).map((line) => (
              <span key={line}>
                <br />
                {line}
              </span>
            ))}
          </p>
        ) : null}
        {recipient.length > 0 ? (
          <p className={styles.paperRecipient}>
            {recipient.map((line, index) => (
              <span key={line}>
                {index > 0 ? <br /> : null}
                {line}
              </span>
            ))}
          </p>
        ) : null}
        <p className={styles.paperDate}>{formatLetterDate(letter.language)}</p>
        <p className={styles.paperSubject}>
          <strong>{subjectLabel}</strong> {content.subject}
        </p>
        <p>{content.salutation}</p>
        {paragraphsOf(content.body).map((paragraph, index) => (
          <p key={index}>{paragraph}</p>
        ))}
        <p>{content.closing}</p>
        {letter.sender.full_name ? <p className={styles.paperSignature}>{letter.sender.full_name}</p> : null}
      </article>
    </div>
  );
}
