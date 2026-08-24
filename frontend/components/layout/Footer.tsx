import { Container } from "./Container";
import styles from "./Footer.module.css";

export function Footer() {
  return (
    <footer className={styles.footer}>
      <Container className={styles.inner}>
        <span>© 2026 TunWork · Conforme RGPD</span>
        <nav className={styles.links} aria-label="Liens legaux">
          <a href="#confidentialite">Confidentialite</a>
          <a href="#conditions">Conditions</a>
          <a href="#aide">Aide</a>
        </nav>
      </Container>
    </footer>
  );
}
