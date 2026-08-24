import { Button } from "@/components/ui/Button";
import styles from "./SectionHeader.module.css";

interface SectionHeaderProps {
  title: string;
  description?: string;
  onAdd?: () => void;
  addLabel?: string;
}

export function SectionHeader({ title, description, onAdd, addLabel = "+ Ajouter" }: SectionHeaderProps) {
  return (
    <div className={styles.header}>
      <div>
        <h2 className={styles.title}>{title}</h2>
        {description ? <p className={styles.description}>{description}</p> : null}
      </div>
      {onAdd ? (
        <Button type="button" variant="secondary" small onClick={onAdd}>
          {addLabel}
        </Button>
      ) : null}
    </div>
  );
}
