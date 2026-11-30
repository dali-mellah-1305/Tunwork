import Link from "next/link";
import type { RecommendedJob } from "@/types/jobs";
import { newLetterHref } from "@/utils/coverLetter";
import styles from "./RecommendedJobCard.module.css";
import { MatchScoreBadge } from "./MatchScoreBadge";

function formatDate(value?: string | null): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium" }).format(date);
}

interface RecommendedJobCardProps {
  job: RecommendedJob;
  /** CV selectionne sur la page : propose par defaut pour la lettre de motivation. */
  cvId?: number;
}

export function RecommendedJobCard({ job, cvId }: RecommendedJobCardProps) {
  const publishedAt = formatDate(job.publication_date);
  const visibleSkills = job.required_skills.slice(0, 6);
  const extraSkillsCount = job.required_skills.length - visibleSkills.length;

  return (
    <article className={styles.card}>
      <div className={styles.header}>
        <div className={styles.headline}>
          <h3 className={styles.title}>{job.job_title}</h3>
          <p className={styles.company}>{job.company}</p>
        </div>
        <MatchScoreBadge score={job.score} />
      </div>

      {job.location || job.contract_type || publishedAt ? (
        <div className={styles.meta}>
          {job.location ? <span>{job.location}</span> : null}
          {job.contract_type ? <span>{job.contract_type}</span> : null}
          {publishedAt ? <span>Publiée le {publishedAt}</span> : null}
        </div>
      ) : null}

      {visibleSkills.length > 0 ? (
        <div className={styles.skills}>
          {visibleSkills.map((skill) => (
            <span
              key={skill}
              className={[styles.skillChip, job.matched_skills.includes(skill) ? styles.skillChipMatched : ""]
                .filter(Boolean)
                .join(" ")}
            >
              {skill}
            </span>
          ))}
          {extraSkillsCount > 0 ? <span className={styles.skillChip}>+{extraSkillsCount}</span> : null}
        </div>
      ) : null}

      {job.description_excerpt ? <p className={styles.excerpt}>{job.description_excerpt}</p> : null}

      {job.reasons.length > 0 ? (
        <ul className={styles.reasons}>
          {job.reasons.map((reason) => (
            <li key={reason}>
              <span aria-hidden="true">✓</span> {reason}
            </li>
          ))}
        </ul>
      ) : null}

      <div className={styles.ctas}>
        <a href={job.job_url} target="_blank" rel="noopener noreferrer" className={styles.cta}>
          Voir l&rsquo;offre →
        </a>
        {job.job_url ? (
          <Link
            href={newLetterHref({
              jobUrl: job.job_url,
              title: job.job_title,
              company: job.company,
              location: job.location ?? undefined,
              contract: job.contract_type ?? undefined,
              cvId,
            })}
            className={styles.cta}
          >
            Lettre de motivation IA
            <span className={styles.srOnly}> pour {job.job_title}</span>
          </Link>
        ) : null}
      </div>
    </article>
  );
}
