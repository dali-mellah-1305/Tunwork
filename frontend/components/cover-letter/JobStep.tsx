import Link from "next/link";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Skeleton } from "@/components/ui/Skeleton";
import { Textarea } from "@/components/ui/Textarea";
import type { CvListItem } from "@/types/cv";
import { LETTER_LIMITS } from "@/types/coverLetter";
import { LETTERS_PATH } from "@/utils/coverLetter";
import styles from "./CoverLetter.module.css";

/** Poste vise tel qu'affiche a l'etape 1, quelle qu'en soit la provenance. */
export interface JobInfo {
  kind: "offer" | "recommended" | "saved";
  title: string;
  company: string | null;
  location: string | null;
  contract: string | null;
  skills: string[];
  /** Offre de la base (`/jobs/[id]`). */
  offerId: number | null;
  /** Annonce d'origine (lien externe, aussi cle de recherche pour les offres recommandees). */
  sourceUrl: string | null;
  expired: boolean;
}

export interface ManualJob {
  title: string;
  company: string;
  context: string;
}

interface JobStepProps {
  cvs: CvListItem[] | null;
  cvError: string | null;
  cvId: number | null;
  onCvChange: (cvId: number) => void;
  job: JobInfo | null;
  isJobLoading: boolean;
  jobNotice: string | null;
  manual: ManualJob;
  onManualChange: (manual: ManualJob) => void;
  errors: Record<string, string>;
  onNext: () => void;
}

function JobSummary({ job }: { job: JobInfo }) {
  const facts = [job.location, job.contract].filter((fact): fact is string => Boolean(fact));
  return (
    <div className={styles.jobSummary}>
      <h3 className={styles.jobTitle}>{job.title}</h3>
      {job.company ? <p className={styles.jobCompany}>{job.company}</p> : null}
      {facts.length > 0 ? (
        <ul className={styles.jobMeta}>
          {facts.map((fact) => (
            <li key={fact}>{fact}</li>
          ))}
        </ul>
      ) : null}
      {job.skills.length > 0 ? (
        <ul className={styles.chips} aria-label="Compétences recherchées">
          {job.skills.slice(0, 10).map((skill) => (
            <li key={skill} className={styles.chip}>
              {skill}
            </li>
          ))}
        </ul>
      ) : null}
      {job.offerId !== null ? (
        <Link href={`/jobs/${job.offerId}`} className={styles.textLink} target="_blank" rel="noopener noreferrer">
          Relire l&rsquo;offre (nouvel onglet)
        </Link>
      ) : job.sourceUrl ? (
        <a href={job.sourceUrl} className={styles.textLink} target="_blank" rel="noopener noreferrer">
          Relire l&rsquo;annonce d&rsquo;origine (nouvel onglet)
        </a>
      ) : null}
    </div>
  );
}

export function JobStep({
  cvs,
  cvError,
  cvId,
  onCvChange,
  job,
  isJobLoading,
  jobNotice,
  manual,
  onManualChange,
  errors,
  onNext,
}: JobStepProps) {
  const hasNoCv = cvs !== null && cvs.length === 0;

  return (
    <section className={styles.card} aria-labelledby="letter-step-job">
      <h2 id="letter-step-job" className={styles.cardTitle}>
        Informations sur l&rsquo;offre
      </h2>
      <p className={styles.cardIntro}>
        La lettre s&rsquo;appuie sur votre CV et sur l&rsquo;offre visée. Vérifiez qu&rsquo;elles sont correctes.
      </p>

      {jobNotice ? <Alert variant="info">{jobNotice}</Alert> : null}
      {job?.expired ? (
        <Alert variant="info">
          Cette offre est expirée : vous pouvez tout de même rédiger une lettre, mais vérifiez qu&rsquo;elle accepte
          encore des candidatures.
        </Alert>
      ) : null}

      {isJobLoading ? (
        <div className={styles.jobSummary} aria-busy="true">
          <Skeleton height={22} width="60%" />
          <Skeleton height={16} width="40%" />
        </div>
      ) : job ? (
        <JobSummary job={job} />
      ) : (
        <div className={styles.fieldGrid}>
          <FormField label="Poste visé" htmlFor="letter-job-title" error={errors.title}>
            <Input
              id="letter-job-title"
              value={manual.title}
              maxLength={LETTER_LIMITS.name}
              invalid={Boolean(errors.title)}
              aria-describedby={errors.title ? "letter-job-title-error" : undefined}
              onChange={(event) => onManualChange({ ...manual, title: event.target.value })}
              placeholder="Ex. : Développeur full stack"
              autoComplete="off"
            />
          </FormField>
          <FormField label="Entreprise (facultatif)" htmlFor="letter-job-company">
            <Input
              id="letter-job-company"
              value={manual.company}
              maxLength={LETTER_LIMITS.name}
              onChange={(event) => onManualChange({ ...manual, company: event.target.value })}
              autoComplete="off"
            />
          </FormField>
          <div className={styles.fieldFull}>
            <FormField
              label="Description du poste ou de l’entreprise (facultatif)"
              htmlFor="letter-job-context"
              hint="Collez l’annonce ou quelques lignes sur l’entreprise : la lettre sera plus précise."
            >
              <Textarea
                id="letter-job-context"
                rows={5}
                value={manual.context}
                maxLength={LETTER_LIMITS.jobContext}
                onChange={(event) => onManualChange({ ...manual, context: event.target.value })}
              />
            </FormField>
            <span className={styles.counter}>
              {manual.context.length} / {LETTER_LIMITS.jobContext}
            </span>
          </div>
        </div>
      )}

      {cvError ? <Alert variant="error">{cvError}</Alert> : null}
      {hasNoCv ? (
        <Alert variant="info">
          Vous n&rsquo;avez pas encore de CV : la lettre s&rsquo;appuie sur vos expériences et compétences.{" "}
          <Link href="/dashboard" className={styles.textLink}>
            Créer un CV
          </Link>
        </Alert>
      ) : (
        <FormField
          label="CV utilisé pour la lettre"
          htmlFor="letter-cv"
          error={errors.cv}
          hint="Seules les informations de ce CV (hors coordonnées) sont transmises au service d’IA."
        >
          {cvs === null && !cvError ? (
            <Skeleton height={44} radius="md" />
          ) : (
            <Select
              id="letter-cv"
              value={cvId ?? ""}
              invalid={Boolean(errors.cv)}
              onChange={(event) => onCvChange(Number(event.target.value))}
            >
              <option value="" disabled>
                Choisir un CV
              </option>
              {(cvs ?? []).map((cv) => (
                <option key={cv.id} value={cv.id}>
                  {cv.name}
                </option>
              ))}
            </Select>
          )}
        </FormField>
      )}

      <div className={styles.actions}>
        <Link href={LETTERS_PATH} className={styles.textLink}>
          Mes lettres enregistrées
        </Link>
        <Button onClick={onNext} disabled={isJobLoading || hasNoCv}>
          Continuer
        </Button>
      </div>
    </section>
  );
}
