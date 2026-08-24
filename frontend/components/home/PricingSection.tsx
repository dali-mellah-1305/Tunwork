import Link from "next/link";
import { Container } from "@/components/layout/Container";
import { Button } from "@/components/ui/Button";
import styles from "./PricingSection.module.css";

const PLANS = [
  {
    name: "Gratuit",
    price: "0 €",
    period: "",
    description: "Pour découvrir TunWork et générer votre premier CV optimisé.",
    features: ["1 CV actif", "Score ATS de base", "Export PDF"],
    featured: false,
  },
  {
    name: "Pro",
    price: "9 €",
    period: "/mois",
    description: "Pour une recherche d'emploi active et multi-candidatures.",
    features: ["CV illimités", "Score ATS avancé", "Adaptation multilingue", "Support prioritaire"],
    featured: true,
  },
  {
    name: "Équipe",
    price: "29 €",
    period: "/mois",
    description: "Pour accompagner plusieurs candidats au sein d'une structure.",
    features: ["Tout Pro inclus", "Jusqu'à 10 membres", "Statistiques d'équipe"],
    featured: false,
  },
];

export function PricingSection() {
  return (
    <section className={styles.section} id="tarifs">
      <Container>
        <div className={styles.heading}>
          <span className={styles.eyebrow}>Tarifs</span>
          <h2 className={styles.title}>Un plan pour chaque étape de votre recherche</h2>
          <p className={styles.subtitle}>Commencez gratuitement, évoluez quand vous en avez besoin.</p>
        </div>

        <div className={styles.grid}>
          {PLANS.map((plan) => (
            <div className={[styles.plan, plan.featured ? styles.featured : ""].join(" ")} key={plan.name}>
              {plan.featured ? <span className={styles.badge}>Populaire</span> : null}
              <div className={styles.planName}>{plan.name}</div>
              <div className={styles.price}>
                {plan.price}
                <span className={styles.period}>{plan.period}</span>
              </div>
              <p className={styles.planDescription}>{plan.description}</p>
              <ul className={styles.featuresList}>
                {plan.features.map((feature) => (
                  <li key={feature}>
                    <span className={styles.checkIcon} aria-hidden="true">
                      ✓
                    </span>
                    {feature}
                  </li>
                ))}
              </ul>
              <Link href="/register">
                <Button variant={plan.featured ? "primary" : "secondary"} fullWidth>
                  Commencer
                </Button>
              </Link>
            </div>
          ))}
        </div>
      </Container>
    </section>
  );
}
