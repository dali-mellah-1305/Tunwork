import { Container } from "@/components/layout/Container";
import styles from "./ProcessSection.module.css";

const STEPS = [
  {
    number: "01",
    title: "Importez vos données",
    text: "Renseignez votre parcours ou importez un CV existant : expériences, formations, compétences.",
  },
  {
    number: "02",
    title: "L'IA optimise",
    text: "TunWork reformule et priorise votre contenu selon l'offre visée pour maximiser la pertinence.",
  },
  {
    number: "03",
    title: "Exportez et postulez",
    text: "Téléchargez un CV prêt à l'emploi, structuré pour passer les filtres ATS des recruteurs.",
  },
];

export function ProcessSection() {
  return (
    <section className={styles.section} id="comment-ca-marche">
      <Container>
        <div className={styles.heading}>
          <span className={styles.eyebrow}>Comment ça marche</span>
          <h2 className={styles.title}>Trois étapes, un CV prêt</h2>
          <p className={styles.subtitle}>De vos informations brutes à un CV optimisé, sans effort.</p>
        </div>

        <div className={styles.grid}>
          {STEPS.map((step) => (
            <div className={styles.step} key={step.number}>
              <div className={styles.number}>{step.number}</div>
              <h3 className={styles.stepTitle}>{step.title}</h3>
              <p className={styles.stepText}>{step.text}</p>
            </div>
          ))}
        </div>
      </Container>
    </section>
  );
}
