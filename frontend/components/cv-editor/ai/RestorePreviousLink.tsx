import styles from "./RestorePreviousLink.module.css";

export function RestorePreviousLink({ onClick }: { onClick: () => void }) {
  return (
    <button type="button" className={styles.link} onClick={onClick}>
      ↺ Restaurer le texte précédent
    </button>
  );
}
