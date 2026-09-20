"use client";
import { useEffect, useState, type FormEvent } from "react";
import { adminBillingService } from "@/services/billing";
import type { Page, Plan, Promotion, PromotionInput } from "@/types/billing";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { money } from "@/utils/billing";
import styles from "./Billing.module.css";

const empty: PromotionInput = { code: "", active: true, kind: "percent", value: 20, starts_at: null, expires_at: null, max_uses: null, plan_ids: [] };
const localDate = (value: string | null) => {
  if (!value) return "";
  const d = new Date(value);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};
export function PromotionAdmin() {
  const [data, setData] = useState<Page<Promotion> | null>(null);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [form, setForm] = useState<PromotionInput>(empty);
  const [id, setId] = useState<string>();
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const load = () => adminBillingService.promotions(page).then(setData);
  useEffect(() => {
    let alive = true;
    Promise.all([adminBillingService.promotions(page), adminBillingService.plans()]).then(([promos, packs]) => { if (alive) { setData(promos); setPlans(packs); } }).catch(e => { if (alive) setError(e.message); });
    return () => { alive = false; };
  }, [page]);
  function field<K extends keyof PromotionInput>(key: K, value: PromotionInput[K]) { setForm(old => ({ ...old, [key]: value })); }
  async function action(run: () => Promise<unknown>, success: string) {
    setBusy(true); setError(""); setMessage("");
    try { await run(); await load(); setMessage(success); }
    catch (e) { setError(e instanceof Error ? e.message : "Action impossible."); }
    finally { setBusy(false); }
  }
  async function save(event: FormEvent) { event.preventDefault(); await action(() => adminBillingService.savePromotion(form, id), "Code enregistré."); }
  return <section className={styles.card}><h2>Codes promotionnels</h2>
    {error && <Alert variant="error">{error}</Alert>}{message && <Alert variant="success">{message}</Alert>}
    {!data ? <p role="status">Chargement…</p> : data.items.length === 0 ? <p>Aucun code pour le moment.</p> : <div className={styles.grid}>{data.items.map(promo => <article className={styles.card} key={promo.id}>
      <h3>{promo.code}</h3><p>{promo.kind === "percent" ? `${promo.value} %` : money(promo.value)} · {promo.active ? "Actif" : "Inactif"}</p>
      <p>{promo.paid_uses} paiement(s) confirmé(s){promo.max_uses !== null ? ` · ${promo.reserved_uses}/${promo.max_uses} places réservées ou utilisées` : " · Utilisations illimitées"}</p>
      <div className={styles.row}><Button small variant="secondary" disabled={busy} onClick={() => { setId(promo.id); setForm(promo); }}>Modifier le code</Button>
        <Button small variant="secondary" disabled={busy} onClick={() => action(() => adminBillingService.savePromotion({ ...promo, active: !promo.active }, promo.id), "Statut du code modifié.")}>{promo.active ? "Désactiver" : "Activer"}</Button></div>
    </article>)}</div>}
    <div className={styles.row}><Button small variant="secondary" disabled={page === 1 || busy} onClick={() => setPage(p => p - 1)}>Précédent</Button><span>Page {page}</span>
      <Button small variant="secondary" disabled={!data || page * 50 >= data.total || busy} onClick={() => setPage(p => p + 1)}>Suivant</Button></div>
    <div className={styles.row}><h3>{id ? "Modifier le code" : "Créer un code"}</h3>
      {id && <Button small variant="secondary" disabled={busy} onClick={() => { setId(undefined); setForm(empty); }}>Nouveau code</Button>}</div>
    <form className={styles.form} onSubmit={save}>
      <label>Code<input required pattern="[A-Z0-9_-]{3,40}" maxLength={40} disabled={busy || Boolean(id)} value={form.code} onChange={e => field("code", e.target.value.toUpperCase())} /></label>
      <Button type="button" variant="secondary" disabled={busy || Boolean(id)} onClick={() => action(async () => field("code", (await adminBillingService.generateCode()).code), "Code généré : enregistrez-le pour l’utiliser.")}>Générer un code aléatoire</Button>
      <label>Type de remise<select disabled={busy} value={form.kind} onChange={e => field("kind", e.target.value as "percent" | "fixed")}><option value="percent">Pourcentage</option><option value="fixed">Montant fixe en millimes</option></select></label>
      <label>{form.kind === "percent" ? "Remise (%)" : "Remise (millimes)"}<input type="number" required min={1} max={form.kind === "percent" ? 99 : 100000000} disabled={busy} value={form.value} onChange={e => field("value", Number(e.target.value))} /></label>
      <label>Date de début (heure locale)<input type="datetime-local" disabled={busy} value={localDate(form.starts_at)} onChange={e => field("starts_at", e.target.value ? new Date(e.target.value).toISOString() : null)} /></label>
      <label>Date d’expiration (heure locale)<input type="datetime-local" disabled={busy} value={localDate(form.expires_at)} onChange={e => field("expires_at", e.target.value ? new Date(e.target.value).toISOString() : null)} /></label>
      <label>Utilisations maximales (vide = illimité)<input type="number" min={1} max={10000} disabled={busy || Boolean(id)} value={form.max_uses ?? ""} onChange={e => field("max_uses", e.target.value ? Number(e.target.value) : null)} /></label>
      <label>Statut<select disabled={busy} value={String(form.active)} onChange={e => field("active", e.target.value === "true")}><option value="true">Actif</option><option value="false">Inactif</option></select></label>
      <label className={styles.wide}>Packs autorisés (aucune sélection = tous)<select multiple disabled={busy} value={form.plan_ids} onChange={e => field("plan_ids", Array.from(e.target.selectedOptions, option => option.value))}>
        {plans.filter(p => p.price_millimes > 0).map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      <p className={styles.wide}>La remise du code s’applique après celle du pack. Le montant final doit rester positif. Le code et sa limite sont fixes après création.</p>
      <Button type="submit" isLoading={busy}>Enregistrer le code</Button>
    </form>
  </section>;
}
