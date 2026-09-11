import type { ReactNode } from "react";
import type { DragHandleProps } from "./dnd/SortableItem";
import styles from "./RepeatableItemCard.module.css";

interface RepeatableItemCardProps {
  dragHandle: DragHandleProps;
  title: string;
  badges?: ReactNode;
  onDuplicate: () => void;
  onRemove: () => void;
  children: ReactNode;
}

export function RepeatableItemCard({
  dragHandle,
  title,
  badges,
  onDuplicate,
  onRemove,
  children,
}: RepeatableItemCardProps) {
  return (
    <div className={styles.card}>
      <div className={styles.header}>
        <button
          type="button"
          className={styles.dragHandle}
          aria-label="Réorganiser (maintenir puis utiliser les flèches)"
          {...dragHandle.attributes}
          {...dragHandle.listeners}
        >
          ⠿
        </button>
        <span className={styles.title}>{title}</span>
        {badges ? <span className={styles.badges}>{badges}</span> : null}
        <div className={styles.actions}>
          <button type="button" className={styles.actionButton} onClick={onDuplicate}>
            Dupliquer
          </button>
          <button type="button" className={[styles.actionButton, styles.danger].join(" ")} onClick={onRemove}>
            Supprimer
          </button>
        </div>
      </div>
      <div className={styles.body}>{children}</div>
    </div>
  );
}
