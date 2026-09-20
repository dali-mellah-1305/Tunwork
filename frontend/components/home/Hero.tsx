"use client";
import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import { cvService } from "@/services/cv";
import { Container } from "@/components/layout/Container";
import { Button } from "@/components/ui/Button";
import { CvPreviewCard } from "./CvPreviewCard";
import styles from "./Hero.module.css";

export function Hero() {
  const { isAuthenticated, isLoading } = useAuth();
  const { showToast } = useToast();
  const router = useRouter();
  const creating = useRef(false);
  const [pending, setPending] = useState(false);
  async function createCv() {
    if (!isAuthenticated) { router.push("/register"); return; }
    if (creating.current) return;
    creating.current = true; setPending(true);
    try {
      const cv = await cvService.create();
      router.push(`/dashboard/${cv.id}`);
    } catch (error) {
      showToast(error instanceof Error ? error.message : "Impossible de créer le CV.", "error");
      creating.current = false; setPending(false);
    }
  }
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
              <Button variant="primary" disabled={isLoading} isLoading={pending} onClick={() => void createCv()}>Créer mon CV</Button>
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
