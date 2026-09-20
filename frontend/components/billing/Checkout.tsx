"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { billingService } from "@/services/billing";
import type { Plan, Quote } from "@/types/billing";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Alert";
import { checkoutKey, money } from "@/utils/billing";
import styles from "./Billing.module.css";

export function Checkout({ planId }: { planId: string }) {
  const router = useRouter();
  const [plan, setPlan] = useState<Plan | null>(null);
  const [quote, setQuote] = useState<Quote | null>(null);
  const [promo, setPromo] = useState("");
  const [quotedPromo, setQuotedPromo] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let alive = true;
    Promise.all([billingService.plans(), billingService.quote(planId, "")]).then(([plans, price]) => {
      if (alive) { setPlan(plans.find(p => p.id === planId) ?? null); setQuote(price); }
    }).catch(e => { if (alive) setError(e.message); }).finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, [planId]);
  async function applyPromo() {
    setBusy(true); setError(""); setQuote(null);
    try { setQuote(await billingService.quote(planId, promo)); setQuotedPromo(promo); }
    catch (e) { setError(e instanceof Error ? e.message : "Calcul du prix indisponible."); }
    finally { setBusy(false); }
  }
  async function pay() {
    setBusy(true); setError("");
    try {
      const payment = await billingService.checkout(planId, quotedPromo, checkoutKey(planId, quotedPromo));
      if (payment.status === "PENDING" && payment.checkout_url) window.location.assign(payment.checkout_url);
      else router.push(`/payment/return?transaction=${payment.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Paiement indisponible.");
      setBusy(false);
    }
  }
  if (loading) return <p role="status">Chargement du prix…</p>;
  return <section className={styles.card}>
    <h1>{plan ? `Choisir ${plan.name}` : "Votre achat"}</h1>
    {error && <Alert variant="error">{error}</Alert>}
    {plan && <>
      <p>{plan.description}</p>
      <p className={styles.muted}>Accès pendant {plan.duration_days} jours après confirmation. Aucun prélèvement automatique.
        Un nouvel achat remplace le pack actuel ; les jours restants ne sont pas cumulés.</p>
      <label htmlFor="promo">Code promotionnel (facultatif)</label>
      <div className={styles.row}><Input id="promo" value={promo} maxLength={40} disabled={busy}
        onChange={e => { setPromo(e.target.value); setQuote(null); }} />
        <Button variant="secondary" disabled={busy} onClick={applyPromo}>Recalculer le prix</Button></div>
      {quote && <div aria-live="polite"><p>Prix : {money(quote.amount_millimes)}</p>
        <p>Remise : −{money(quote.discount_millimes)}</p><p className={styles.price}>Total : {money(quote.final_millimes)}</p></div>}
      <Button onClick={pay} disabled={!quote} isLoading={busy}>Payer avec Flouci</Button>
    </>}
    <Link href="/dashboard/subscription">Consulter mes paiements en cours</Link>
    <Link href="/#tarifs">Revenir aux packs</Link>
  </section>;
}
