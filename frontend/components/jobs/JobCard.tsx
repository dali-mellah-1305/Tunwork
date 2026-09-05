import Link from "next/link";
import type { JobOfferListItem } from "@/types/jobOffer";
import styles from "./JobCard.module.css";

function formatDate(value: string | null): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium" }).format(date);
}

interface JobCardProps {
  job: JobOfferListItem;
}

export function JobCard({ job }: JobCardProps) {
  const publishedAt = formatDate(job.publication_date);

  return (
    <Link href={`/jobs/${job.id}`} className={styles.card}>
      <div className={styles.headline}>
        <h3 className={styles.title}>{job.title}</h3>
        {job.company_name ? <p className={styles.company}>{job.company_name}</p> : null}
      </div>

      {job.location || job.contract_type || publishedAt ? (
        <div className={styles.meta}>
          {job.location ? <span>{job.location}</span> : null}
          {job.contract_type ? <span>{job.contract_type}</span> : null}
          {publishedAt ? <span>Publiée le {publishedAt}</span> : null}
        </div>
      ) : null}

      {job.category ? <span className={styles.categoryChip}>{job.category}</span> : null}
    </Link>
  );
}
