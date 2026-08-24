import { Container } from "@/components/layout/Container";
import styles from "./FeaturesSection.module.css";

const FEATURES = [
  {
    icon: "✨",
    title: "Suggestions personnalisées",
    text: "Des reformulations adaptées à votre parcours, générées par l'IA.",
  },
  {
    icon: "🎯",
    title: "Optimisation ATS",
    text: "Une structure et des mots-clés pensés pour les filtres de recrutement.",
  },
  {
    icon: "🌐",
    title: "Adaptation multilingue",
    text: "Générez votre CV dans plusieurs langues sans perdre en pertinence.",
  },
  {
    icon: "📊",
    title: "Scoring de pertinence",
    text: "Un score clair pour mesurer l'adéquation entre votre CV et l'offre.",
  },
];

export function FeaturesSection() {
  return (
    <section className={styles.section} id="fonctionnalites">
      <Container>
        <div className={styles.heading}>
          <span className={styles.eyebrow}>Fonctionnalités</span>
          <h2 className={styles.title}>Une IA pensée pour votre recherche d&apos;emploi</h2>
          <p className={styles.subtitle}>Tout ce qu&apos;il faut pour maximiser vos chances d&apos;être repéré.</p>
        </div>

        <div className={styles.grid}>
          {FEATURES.map((feature) => (
            <div className={styles.card} key={feature.title}>
              <div className={styles.iconWrap} aria-hidden="true">
                {feature.icon}
              </div>
              <h3 className={styles.cardTitle}>{feature.title}</h3>
              <p className={styles.cardText}>{feature.text}</p>
            </div>
          ))}
        </div>
      </Container>
    </section>
  );
}
