"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { billingService } from "@/services/billing";
import type { Page, Payment } from "@/types/billing";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { money, paymentLabels } from "@/utils/billing";
import styles from "@/components/billing/Billing.module.css";
export default function SubscriptionPage() {
  const [data, setData] = useState<Page<Payment> | null>(null);
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  useEffect(() => {
    let alive = true; setData(null); setError("");
    billingService.transactions(page).then(result => { if (alive) setData(result); }).catch(e => { if (alive) setError(e.message); });
    return () => { alive = false; };
  }, [page]);
  return <div className={styles.page}><h1>Mon abonnement</h1>
    <section className={styles.card}><h2>Historique des paiements</h2>
      {error && <Alert variant="error">{error}</Alert>}
      {!data && !error ? <p role="status">Chargement…</p> : data?.items.length === 0 ? <p>Aucun paiement pour le moment.</p> :
        data?.items.map(payment => <div className={styles.card} key={payment.id}>
          <strong>{payment.plan.name} · {money(payment.final_millimes)}</strong>
          <p>{paymentLabels[payment.status]} · {new Date(payment.created_at).toLocaleDateString("fr-FR")}</p>
          <Link href={`/payment/return?transaction=${payment.id}`}>Consulter le paiement</Link>
        </div>)}
      <div className={styles.row}><Button variant="secondary" disabled={page === 1} onClick={() => setPage(p => p - 1)}>Précédent</Button>
        <span>Page {page}</span><Button variant="secondary" disabled={!data || page * 20 >= data.total} onClick={() => setPage(p => p + 1)}>Suivant</Button></div>
    </section>
  </div>;
}
