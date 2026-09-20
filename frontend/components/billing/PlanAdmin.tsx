"use client";
import { useEffect, useState, type FormEvent } from "react";
import { adminBillingService } from "@/services/billing";
import type { Plan, PlanInput } from "@/types/billing";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { money } from "@/utils/billing";
import styles from "./Billing.module.css";

const empty: PlanInput = { name: "", slug: "", description: "", price_millimes: 1000, currency: "TND", duration_days: 30, features: [], active: false, display_order: 0, badge: "", discount_percent: 0 };
export function PlanAdmin() {
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [form, setForm] = useState<PlanInput>(empty);
  const [id, setId] = useState<string>();
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [archive, setArchive] = useState<Plan | null>(null);
  const load = () => adminBillingService.plans().then(setPlans);
  useEffect(() => { load().catch(e => setError(e.message)); }, []);
  function field<K extends keyof PlanInput>(key: K, value: PlanInput[K]) { setForm(old => ({ ...old, [key]: value })); }
  async function action(run: () => Promise<unknown>, success: string) {
    setBusy(true); setError(""); setMessage("");
    try { await run(); await load(); setMessage(success); setArchive(null); }
    catch (e) { setError(e instanceof Error ? e.message : "Action impossible."); }
    finally { setBusy(false); }
  }
  async function save(event: FormEvent) {
    event.preventDefault();
    await action(() => adminBillingService.savePlan(form, id), "Pack enregistré.");
  }
  return <section className={styles.card}><h2>Gestion des packs</h2>
    {error && <Alert variant="error">{error}</Alert>}{message && <Alert variant="success">{message}</Alert>}
    {!plans ? <p role="status">Chargement…</p> : <div className={styles.grid}>{plans.map(plan => <article className={styles.card} key={plan.id}>
      <h3>{plan.name}</h3><p>{money(plan.price_millimes)} / {plan.duration_days} jours</p>
      <p>{plan.archived ? "Archivé" : plan.active ? "Actif" : "Inactif"} · Remise : {plan.discount_percent} %</p>
      <div className={styles.row}><Button small variant="secondary" disabled={busy || plan.archived} onClick={() => { setForm(plan); setId(plan.id); setMessage(""); }}>Modifier</Button>
        <Button small variant="secondary" disabled={busy || plan.archived} onClick={() => action(() => adminBillingService.savePlan({ ...plan, active: !plan.active }, plan.id), "Statut du pack modifié.")}>{plan.active ? "Désactiver" : "Activer"}</Button>
        {plan.slug !== "free" && !plan.archived && <Button small variant="ghost" disabled={busy} onClick={() => setArchive(plan)}>Archiver</Button>}</div>
    </article>)}</div>}
    {archive && <div role="alert" className={styles.card}><p>Archiver {archive.name} ? Le pack ne sera plus proposé ; son historique sera conservé.</p>
      <div className={styles.row}><Button disabled={busy} onClick={() => action(() => adminBillingService.archivePlan(archive.id), "Pack archivé.")}>Confirmer l’archivage</Button>
      <Button variant="secondary" disabled={busy} onClick={() => setArchive(null)}>Annuler</Button></div></div>}
    <div className={styles.row}><h3>{id ? "Modifier le pack" : "Créer un pack"}</h3>
      {id && <Button small variant="secondary" disabled={busy} onClick={() => { setId(undefined); setForm(empty); }}>Nouveau pack</Button>}</div>
    <form className={styles.form} onSubmit={save}>
      <label>Nom<input required maxLength={200} disabled={busy} value={form.name} onChange={e => field("name", e.target.value)} /></label>
      <label>Slug<input required pattern="[a-z0-9]+(-[a-z0-9]+)*" maxLength={80} disabled={busy || form.slug === "free"} value={form.slug} onChange={e => field("slug", e.target.value)} /></label>
      <label>Prix en millimes (1 TND = 1000)<input type="number" required min={form.slug === "free" ? 0 : 1} max={100000000} step={1} disabled={busy || form.slug === "free"} value={form.price_millimes} onChange={e => field("price_millimes", Number(e.target.value))} /></label>
      <label>Durée en jours<input type="number" required min={1} max={3660} disabled={busy} value={form.duration_days} onChange={e => field("duration_days", Number(e.target.value))} /></label>
      <label>Remise du pack (%)<input type="number" required min={0} max={99} disabled={busy || form.slug === "free"} value={form.discount_percent} onChange={e => field("discount_percent", Number(e.target.value))} /></label>
      <label>Ordre d’affichage<input type="number" required min={0} max={10000} disabled={busy} value={form.display_order} onChange={e => field("display_order", Number(e.target.value))} /></label>
      <label>Badge<input maxLength={60} disabled={busy} value={form.badge} onChange={e => field("badge", e.target.value)} /></label>
      <label>Statut<select disabled={busy} value={String(form.active)} onChange={e => field("active", e.target.value === "true")}><option value="false">Inactif / brouillon</option><option value="true">Actif</option></select></label>
      <label className={styles.wide}>Description<textarea maxLength={2000} disabled={busy} value={form.description} onChange={e => field("description", e.target.value)} /></label>
      <label className={styles.wide}>Fonctionnalités incluses (une par ligne)<textarea rows={5} disabled={busy} value={form.features.join("\n")} onChange={e => field("features", e.target.value.split("\n"))} /></label>
      <p className={styles.wide}>Les fonctionnalités décrivent l’offre. Les quotas existants restent communs à tous les comptes.</p>
      <Button type="submit" isLoading={busy}>Enregistrer le pack</Button>
    </form>
  </section>;
}
