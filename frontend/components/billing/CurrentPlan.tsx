"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { billingService } from "@/services/billing";
import type { Subscription } from "@/types/billing";
import styles from "./Billing.module.css";

export function CurrentPlan() {
  const [plan, setPlan] = useState<Subscription | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let alive = true;
    const refresh = () => billingService.subscription().then(data => { if (alive) { setPlan(data); setError(false); } }).catch(() => { if (alive) setError(true); });
    void refresh();
    window.addEventListener("billing-updated", refresh);
    return () => { alive = false; window.removeEventListener("billing-updated", refresh); };
  }, []);
  return <aside className={styles.compact} aria-label="Abonnement actuel">
    {error ? <p>Abonnement indisponible pour le moment.</p> : !plan ? <p role="status">Chargement de l’abonnement…</p> : <>
      <strong>{plan.name}</strong>
      {plan.slug !== "free" && plan.ends_at && <p>Actif jusqu’au {new Date(plan.ends_at).toLocaleDateString("fr-FR")}</p>}
      {plan.status === "expired" && <p>Votre abonnement {plan.previous_plan} a expiré.</p>}
      <Link href="/#tarifs">{plan.slug === "free" ? "Passer à Pro" : "Voir les packs"}</Link>
    </>}
    <Link href="/dashboard/subscription">Abonnement et paiements</Link>
  </aside>;
}
