import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import type { AiQuota } from "@/types/cvQuota";
import {
  LETTER_LANGUAGE_OPTIONS,
  LETTER_LENGTH_OPTIONS,
  LETTER_TONE_OPTIONS,
  LETTER_TYPE_OPTIONS,
  optionLabel,
} from "@/utils/coverLetter";
import type { LetterSettings } from "./CustomizeStep";
import styles from "./CoverLetter.module.css";

interface GenerateStepProps {
  jobTitle: string;
  company: string | null;
  cvName: string | null;
  settings: LetterSettings;
  isGenerating: boolean;
  /** Une lettre existe deja : la generation la remplace. */
  hasLetter: boolean;
  error: string | null;
  quota: AiQuota | null;
  onBack: () => void;
  onGenerate: () => void;
}

function quotaMessage(quota: AiQuota): string {
  if (quota.remaining === 0) {
    return `Vous avez utilisé vos ${quota.limit} générations disponibles sur 24 heures.`;
  }
  const plural = quota.remaining > 1 ? "s" : "";
  return `Il vous reste ${quota.remaining} génération${plural} sur ${quota.limit} dans les prochaines 24 heures.`;
}

export function GenerateStep({
  jobTitle,
  company,
  cvName,
  settings,
  isGenerating,
  hasLetter,
  error,
  quota,
  onBack,
  onGenerate,
}: GenerateStepProps) {
  const label = hasLetter ? "Régénérer ma lettre de motivation" : "Générer ma lettre de motivation";

  return (
    <section className={styles.card} aria-labelledby="letter-step-generate" aria-busy={isGenerating}>
      <h2 id="letter-step-generate" className={styles.cardTitle}>
        Génération par IA
      </h2>
      <p className={styles.cardIntro}>Vérifiez le récapitulatif, puis lancez la rédaction.</p>

      <dl className={styles.recap}>
        <dt>Poste</dt>
        <dd>{company ? `${jobTitle} — ${company}` : jobTitle}</dd>
        {cvName ? (
          <>
            <dt>CV</dt>
            <dd>{cvName}</dd>
          </>
        ) : null}
        <dt>Type</dt>
        <dd>{optionLabel(LETTER_TYPE_OPTIONS, settings.letterType)}</dd>
        <dt>Style</dt>
        <dd>
          {optionLabel(LETTER_TONE_OPTIONS, settings.tone)} · {optionLabel(LETTER_LANGUAGE_OPTIONS, settings.language)}{" "}
          · {optionLabel(LETTER_LENGTH_OPTIONS, settings.length).toLowerCase()}
        </dd>
      </dl>

      {hasLetter ? (
        <Alert variant="info">Cette lettre existe déjà : la régénération remplacera son contenu actuel.</Alert>
      ) : null}
      {error ? <Alert variant="error">{error}</Alert> : null}

      <div role="status" aria-live="polite">
        {isGenerating ? (
          <div className={styles.statusBox}>
            <Spinner size={20} />
            <span>Rédaction de votre lettre en cours… Cela peut prendre jusqu&rsquo;à une minute.</span>
          </div>
        ) : quota ? (
          <p className={styles.note}>{quotaMessage(quota)}</p>
        ) : null}
      </div>

      <p className={styles.note}>
        Chaque génération consomme un de vos essais de génération IA. Les retouches (améliorer, raccourcir, développer,
        changer le ton) n&rsquo;en consomment pas.
      </p>

      <div className={styles.actions}>
        <Button variant="secondary" onClick={onBack} disabled={isGenerating}>
          Retour
        </Button>
        <Button onClick={onGenerate} isLoading={isGenerating} disabled={quota?.remaining === 0}>
          {isGenerating ? "Génération en cours…" : label}
        </Button>
      </div>
    </section>
  );
}
