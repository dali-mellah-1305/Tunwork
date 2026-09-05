import { Button } from "./Button";
import styles from "./Pagination.module.css";

interface PaginationProps {
  page: number;
  totalPages: number;
  onChange: (page: number) => void;
}

/** Pagination "Précédent / Page X / Y / Suivant", identique sur les tableaux admin et candidat. */
export function Pagination({ page, totalPages, onChange }: PaginationProps) {
  if (totalPages <= 1) return null;

  return (
    <div className={styles.pagination}>
      <Button variant="secondary" small disabled={page <= 1} onClick={() => onChange(page - 1)}>
        Précédent
      </Button>
      <span className={styles.pageInfo}>
        Page {page} / {totalPages}
      </span>
      <Button variant="secondary" small disabled={page >= totalPages} onClick={() => onChange(page + 1)}>
        Suivant
      </Button>
    </div>
  );
}
