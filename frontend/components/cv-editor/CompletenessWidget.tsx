import type { Cv } from "@/types/cv";
import styles from "./CompletenessWidget.module.css";

function nextAction(cv: Cv): string | null {
  if (!(cv.first_name && cv.last_name && cv.email && cv.phone)) {
    return "Complétez vos coordonnées de contact.";
  }
  if (!cv.headline) {
    return "Ajoutez un titre professionnel.";
  }
  if (!cv.professional_summary) {
    return "Rédigez votre profil professionnel.";
  }
  if (cv.experiences.length === 0) {
    return "Ajoutez au moins une expérience professionnelle.";
  }
  if (cv.education_entries.length === 0) {
    return "Ajoutez votre formation.";
  }
  if (cv.skills.length < 3) {
    return "Ajoutez au moins 3 compétences pour améliorer votre CV.";
  }
  if (cv.languages.length === 0) {
    return "Ajoutez au moins une langue parlée.";
  }
  return null;
}

export function CompletenessWidget({ cv }: { cv: Cv }) {
  const hint = nextAction(cv);

  return (
    <div className={styles.widget}>
      <div className={styles.header}>
        <span className={styles.label}>Votre CV est complété à</span>
        <span className={styles.score}>{cv.completeness_score}%</span>
      </div>
      <div className={styles.track}>
        <div className={styles.fill} style={{ width: `${cv.completeness_score}%` }} />
      </div>
      {hint ? <p className={styles.hint}>{hint}</p> : null}
    </div>
  );
}
