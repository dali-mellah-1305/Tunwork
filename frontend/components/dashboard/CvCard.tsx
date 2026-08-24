import Link from "next/link";
import { Menu } from "@/components/ui/Menu";
import type { CvListItem } from "@/types/cv";
import styles from "./CvCard.module.css";

function formatUpdatedAt(value: string): string {
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

interface CvCardProps {
  cv: CvListItem;
  onRename: (cv: CvListItem) => void;
  onDuplicate: (cv: CvListItem) => void;
  onDelete: (cv: CvListItem) => void;
}

export function CvCard({ cv, onRename, onDuplicate, onDelete }: CvCardProps) {
  return (
    <div className={styles.card}>
      <div className={styles.header}>
        <span className={[styles.status, cv.status === "completed" ? styles.completed : ""].join(" ")}>
          {cv.status === "completed" ? "Terminé" : "Brouillon"}
        </span>
        <Menu
          trigger={<span aria-hidden="true">⋯</span>}
          ariaLabel={`Actions pour ${cv.name}`}
          items={[
            { label: "Renommer", onClick: () => onRename(cv) },
            { label: "Dupliquer", onClick: () => onDuplicate(cv) },
            { label: "Supprimer", onClick: () => onDelete(cv), danger: true },
          ]}
        />
      </div>

      <Link href={`/dashboard/${cv.id}`} className={styles.titleLink}>
        <h3 className={styles.title}>{cv.name}</h3>
      </Link>

      <div className={styles.progress}>
        <div className={styles.progressTrack}>
          <div className={styles.progressFill} style={{ width: `${cv.completeness_score}%` }} />
        </div>
        <span className={styles.progressLabel}>{cv.completeness_score}% complété</span>
      </div>

      <p className={styles.updatedAt}>Modifié le {formatUpdatedAt(cv.updated_at)}</p>

      <Link href={`/dashboard/${cv.id}`} className={styles.openLink}>
        Ouvrir →
      </Link>
    </div>
  );
}
