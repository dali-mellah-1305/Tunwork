"use client";
import { useEffect, useState } from "react";
import { adminBillingService } from "@/services/billing";
import type { Page, Payment } from "@/types/billing";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { money, paymentLabels } from "@/utils/billing";
import styles from "./Billing.module.css";
export function TransactionAdmin() {
  const [data, setData] = useState<Page<Payment> | null>(null);
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [ids, setIds] = useState<Record<string, string>>({});
  useEffect(() => {
    let alive = true;
    adminBillingService.transactions(page).then(result => { if (alive) setData(result); }).catch(e => { if (alive) setError(e.message); });
    return () => { alive = false; };
  }, [page]);
  async function recover(payment: Payment) {
    setBusy(true); setError("");
    try {
      await adminBillingService.recover(payment.id, ids[payment.id] ?? "");
      setData(await adminBillingService.transactions(page));
    } catch (e) { setError(e instanceof Error ? e.message : "Vérification impossible."); }
    finally { setBusy(false); }
  }
  return <section className={styles.card}><h2>Transactions</h2>
    <p>Pour une création sans réponse, retrouvez le paiement dans le portail Flouci grâce à la référence interne, puis rattachez son identifiant. Le serveur vérifiera la référence et le montant avant activation.</p>
    {error && <Alert variant="error">{error}</Alert>}
    {!data ? <p role="status">Chargement…</p> : data.items.length === 0 ? <p>Aucune transaction.</p> : <div className={styles.tableWrap}><table className={styles.table}><thead><tr><th>Référence / utilisateur</th><th>Pack / montant</th><th>Statut</th><th>Suivi</th></tr></thead>
      <tbody>{data.items.map(payment => <tr key={payment.id}>
        <td><p className={styles.reference}>{payment.id}</p>Utilisateur #{payment.user_id}<p>{new Date(payment.created_at).toLocaleString("fr-FR")}</p></td>
        <td>{payment.plan.name}<p>{money(payment.final_millimes)}</p></td><td>{paymentLabels[payment.status]}</td>
        <td>{payment.provider_payment_id ? <p className={styles.reference}>{payment.provider_payment_id}</p> : ["REVIEW", "CREATING"].includes(payment.status) ?
          <form className={styles.form} onSubmit={e => { e.preventDefault(); void recover(payment); }}>
            <label className={styles.wide}>Identifiant Flouci<input required pattern="[A-Za-z0-9_-]{1,200}" disabled={busy} value={ids[payment.id] ?? ""} onChange={e => setIds(old => ({ ...old, [payment.id]: e.target.value }))} /></label>
            <Button small type="submit" isLoading={busy}>Vérifier et rattacher</Button></form> : "—"}</td>
      </tr>)}</tbody></table></div>}
    <div className={styles.row}><Button variant="secondary" disabled={page === 1 || busy} onClick={() => setPage(p => p - 1)}>Précédent</Button><span>Page {page}</span>
      <Button variant="secondary" disabled={!data || page * 20 >= data.total || busy} onClick={() => setPage(p => p + 1)}>Suivant</Button></div>
  </section>;
}
