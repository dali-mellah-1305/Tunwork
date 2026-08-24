import Link from "next/link";
import { Container } from "@/components/layout/Container";
import { Button } from "@/components/ui/Button";
import { CvPreviewCard } from "./CvPreviewCard";
import styles from "./Hero.module.css";

export function Hero() {
  return (
    <section className={styles.hero}>
      <Container>
        <div className={styles.grid}>
          <div>
            <span className={styles.badge}>✨ Propulsé par l&apos;intelligence artificielle</span>
            <h1 className={styles.title}>
              Un CV qui passe les filtres, <span className="italic-serif">écrit avec vous.</span>
            </h1>
            <p className={styles.description}>
              TunWork analyse vos expériences et l&apos;offre visée pour générer un CV optimisé pour les
              filtres ATS, en quelques minutes.
            </p>
            <div className={styles.ctaRow}>
              <Link href="/register">
                <Button variant="primary">Générer mon CV</Button>
              </Link>
              <a href="#fonctionnalites">
                <Button variant="secondary">Voir les templates</Button>
              </a>
            </div>
            <p className={styles.microcopy}>Gratuit pour commencer · Aucune carte requise</p>
          </div>

          <CvPreviewCard />
        </div>
      </Container>
    </section>
  );
}
