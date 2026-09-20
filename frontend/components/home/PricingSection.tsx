"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Container } from "@/components/layout/Container";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { billingService } from "@/services/billing";
import type { Plan } from "@/types/billing";
import { money, purchaseHref } from "@/utils/billing";
import styles from "./PricingSection.module.css";

export function PricingSection() {
  const { isAuthenticated, isLoading } = useAuth();
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let alive = true;
    setError(false);
    billingService.plans().then(data => { if (alive) setPlans(data); }).catch(() => { if (alive) setError(true); });
    return () => { alive = false; };
  }, [retry]);
  return <section className={styles.section} id="tarifs"><Container>
    <div className={styles.heading}><span className={styles.eyebrow}>Tarifs</span>
      <h2 className={styles.title}>Un plan pour chaque étape de votre recherche</h2>
      <p className={styles.subtitle}>Commencez gratuitement, évoluez quand vous en avez besoin. Paiement sécurisé en dinars tunisiens.</p>
    </div>
    {error ? <div role="alert">Impossible de charger les tarifs. <Button variant="secondary" onClick={() => setRetry(x => x + 1)}>Réessayer</Button></div>
      : !plans ? <p role="status">Chargement des packs…</p> : plans.length === 0 ? <p>Les packs seront disponibles prochainement.</p> :
      <div className={styles.grid}>{plans.map(plan => <article className={[styles.plan, plan.badge ? styles.featured : ""].join(" ")} key={plan.id}>
        {plan.badge && <span className={styles.badge}>{plan.badge}</span>}
        <h3 className={styles.planName}>{plan.name}</h3>
        {plan.discount_percent > 0 && <p><s>{money(plan.price_millimes)}</s> −{plan.discount_percent} %</p>}
        <div className={styles.price}>{money(plan.price_millimes - Math.floor(plan.price_millimes * plan.discount_percent / 100))}
          {plan.price_millimes > 0 && <span className={styles.period}> / {plan.duration_days} jours</span>}</div>
        <p className={styles.planDescription}>{plan.description}</p>
        <ul className={styles.featuresList}>{plan.features.map(feature => <li key={feature}><span className={styles.checkIcon} aria-hidden="true">✓</span>{feature}</li>)}</ul>
        {isLoading ? <Button fullWidth disabled>Chargement…</Button> : <Link href={plan.price_millimes === 0 ? (isAuthenticated ? "/dashboard" : "/register") : purchaseHref(plan.id, isAuthenticated)}>
          <Button fullWidth variant={plan.badge ? "primary" : "secondary"}>{plan.price_millimes === 0 ? "Commencer gratuitement" : `Choisir ${plan.name}`}</Button>
        </Link>}
      </article>)}</div>}
  </Container></section>;
}
