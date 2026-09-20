"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { billingService } from "@/services/billing";
import type { Payment } from "@/types/billing";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { clearCheckoutKeys, isOpenPayment, money, paymentLabels } from "@/utils/billing";
import styles from "./Billing.module.css";

export function PaymentResult({ id }: { id: string }) {
  const [payment, setPayment] = useState<Payment | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [cooldown, setCooldown] = useState(false);
  const refresh = useCallback(async () => {
    setBusy(true); setError("");
    try {
      // URL result/success/fail parameters are deliberately never consulted.
      const result = await billingService.verify(id);
      setPayment(result);
      if (!isOpenPayment(result.status)) clearCheckoutKeys();
      if (result.status === "PAID") window.dispatchEvent(new Event("billing-updated"));
    } catch (e) { setError(e instanceof Error ? e.message : "Vérification indisponible."); }
    finally { setBusy(false); setCooldown(true); }
  }, [id]);
  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => {
    if (!cooldown) return;
    const timer = window.setTimeout(() => setCooldown(false), 30000);
    return () => window.clearTimeout(timer);
  }, [cooldown]);
  return <section className={styles.card}>
    <h1>{payment ? paymentLabels[payment.status] : "Vérification du paiement"}</h1>
    {busy && <p role="status">Vérification auprès de Flouci…</p>}
    {error && <Alert variant="error">{error}</Alert>}
    {payment && <>
      <p>{payment.plan.name} · {money(payment.final_millimes)}</p>
      {payment.status === "PAID" ? <Alert variant="success">Votre paiement est confirmé. Consultez votre abonnement et sa date de fin dans votre espace.</Alert>
        : payment.status === "REFUNDED" ? <p>Ce paiement a été remboursé.</p>
        : payment.status === "REVIEW" || payment.status === "CREATING" ? <p>La création du paiement doit être vérifiée. Communiquez la référence ci-dessous au support avant un nouvel achat.</p>
        : payment.status === "PENDING" ? <p>Votre paiement n’est pas encore confirmé. Vous pouvez vérifier à nouveau dans 30 secondes.</p>
        : <p>Aucun abonnement n’a été activé pour ce paiement.</p>}
      {payment.status === "PENDING" && payment.checkout_url && <a href={payment.checkout_url}>Reprendre le paiement sur Flouci</a>}
    </>}
    <p className={styles.reference}>Référence : {id}</p>
    {(!payment || isOpenPayment(payment.status)) && <Button onClick={refresh} disabled={cooldown || busy}>Vérifier à nouveau{cooldown ? " (30 s)" : ""}</Button>}
    <Link href="/dashboard/subscription">Mon abonnement et mes paiements</Link>
    {payment && !isOpenPayment(payment.status) && <Link href="/#tarifs">Voir les packs</Link>}
  </section>;
}
