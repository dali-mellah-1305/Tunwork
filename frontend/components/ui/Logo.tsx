import Link from "next/link";
import styles from "./Logo.module.css";

export function Logo() {
  return (
    <Link href="/" className={styles.logo} aria-label="TunWork - Accueil">
      <span className={styles.mark} aria-hidden="true">
        TW
      </span>
      <span className={styles.name}>TunWork</span>
    </Link>
  );
}
