"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { Textarea } from "@/components/ui/Textarea";
import { Select } from "@/components/ui/Select";
import { Modal } from "@/components/ui/Modal";
import { CvDocument } from "@/components/cv-preview/CvDocument";
import { CvPreviewStage } from "@/components/cv-preview/CvPreviewStage";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvService, hydrateCv } from "@/services/cv";
import { cvWorkspace, type Tone, type WorkspaceProposal } from "@/services/cvWorkspace";
import type { Cv } from "@/types/cv";
import type { AiQuota } from "@/types/cvQuota";
import styles from "./ComposePanel.module.css";

const TONES: [Tone, string][] = [["professional", "Professionnel"], ["executive", "Cadre / Direction"],
  ["creative", "Créatif"], ["concise", "Concis"], ["impactful", "Impact / Verbes d’action"]];
const PRESETS = [
  ["Premier emploi", "Poste recherché : …\nFormation et dates : …\nStages et missions : …\nProjets réalisés : …\nCompétences et langues : …"],
  ["Profil expérimenté", "Poste recherché : …\nExpériences (poste, entreprise, dates) : …\nMissions et résultats réels : …\nFormations, compétences et certifications : …"],
  ["Reconversion", "Objectif de reconversion : …\nParcours actuel et dates : …\nCompétences transférables : …\nFormations et projets liés au nouveau métier : …"],
];

export function ComposePanel() {
  const { cv, flushPending, reload } = useCvEditor();
  const { showToast } = useToast();
  const [prompt, setPrompt] = useState("");
  const [tone, setTone] = useState<Tone>("professional");
  const [language, setLanguage] = useState(cv?.language === "en" ? "en" : "fr");
  const [onePageFit, setOnePageFit] = useState(true);
  const [busy, setBusy] = useState(false);
  const [quota, setQuota] = useState<AiQuota | null>(null);
  const lock = useRef(false);
  const [error, setError] = useState<string | null>(null);
  const [proposal, setProposal] = useState<WorkspaceProposal | null>(null);
  const [base, setBase] = useState<Cv | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  useEffect(() => {
    let cancelled = false;
    if (cv) void cvWorkspace.quota(cv.id).then(value => {
      if (!cancelled) setQuota(value);
    }).catch(() => { /* Generation remains available when quota lookup fails. */ });
    return () => { cancelled = true; };
  }, [cv?.id]);
  const preview = useMemo(() => base && proposal ? hydrateCv({ ...base, ...proposal.content,
    ...(proposal.content.photo_data !== undefined ? { photo_url: proposal.content.photo_data } : {}) }) : null,
    [base, proposal]);

  async function run(action: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true; setBusy(true); setError(null);
    try { await action(); }
    catch (e) { setError(e instanceof Error ? e.message : "Une erreur est survenue."); }
    finally { lock.current = false; setBusy(false); }
  }
  async function prepare(text?: string) {
    if (!cv || !(await flushPending())) throw new Error("Sauvegardez vos modifications avant de continuer.");
    const saved = await cvService.get(cv.id);
    setBase(saved);
    try {
      const result = text === undefined
        ? await cvWorkspace.compose(cv.id, prompt, tone, language, onePageFit)
        : await cvWorkspace.importJson(cv.id, text);
      setProposal(result);
      if (result.quota) setQuota(result.quota);
    } finally {
      if (text === undefined) {
        try { setQuota(await cvWorkspace.quota(cv.id)); } catch { /* Keep the last known quota. */ }
      }
    }
  }
  async function apply() {
    if (!cv || !proposal) return;
    if (!(await flushPending())) throw new Error("La sauvegarde a échoué.");
    await cvWorkspace.apply(cv.id, proposal);
    setProposal(null);
    await reload();
    showToast("Contenu sauvegardé. Vous pouvez le modifier ou annuler son application.", "success");
  }
  async function exportJson() {
    if (!cv || !(await flushPending())) throw new Error("La sauvegarde a échoué.");
    const saved = await cvService.get(cv.id);
    let photoData: string | null = null;
    if (saved.photo_url?.startsWith("/api/uploads/cv_photos/")) {
      const response = await fetch(saved.photo_url, { credentials: "include" });
      if (!response.ok) throw new Error("Impossible de joindre la photo à la sauvegarde.");
      const photo = await response.blob();
      photoData = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = () => reject(new Error("Lecture de la photo impossible."));
        reader.readAsDataURL(photo);
      });
    }
    const blob = new Blob([JSON.stringify({ format: "tunwork-cv-v1", content: { ...saved, photo_data: photoData } }, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a"); link.href = url; link.download = `cv-${cv.id}.json`; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <section className={styles.panel} aria-label="Génération de CV">
    <h1>Créez votre CV avec l’IA</h1>
    <p>Décrivez votre parcours ou collez vos notes. Relisez le résultat, puis personnalisez chaque section.</p>
    {quota && <p role="status">Générations restantes : {quota.remaining} / {quota.limit}.
      {quota.remaining === 0 && quota.next_available_at ? ` Prochain essai disponible le ${new Date(quota.next_available_at).toLocaleString("fr-FR")}.` : ""}
      {" "}Les améliorations du CV ne consomment pas ces essais.</p>}
    {error && <Alert variant="error">{error}</Alert>}
    <details><summary>Guides pour décrire mon parcours</summary><div className={styles.controls}>
      {PRESETS.map(([label, text]) => <Button key={label} small variant="secondary" disabled={busy} onClick={() => setPrompt(text)}>{label}</Button>)}
    </div></details>
    <label htmlFor="cv-prompt">Votre parcours et le poste recherché</label>
    <Textarea id="cv-prompt" rows={4} maxLength={20000} value={prompt} onChange={(e) => setPrompt(e.target.value)} disabled={busy}
      placeholder="Mes expériences, mes formations, mes compétences et mes objectifs…" />
    <div className={styles.controls}>
      <label>Ton<Select value={tone} disabled={busy} onChange={(e) => setTone(e.target.value as Tone)}>
        {TONES.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </Select></label>
      <label>Langue<Select value={language} disabled={busy} onChange={(e) => setLanguage(e.target.value)}><option value="fr">Français</option><option value="en">English</option></Select></label>
      <label><input type="checkbox" checked={onePageFit} disabled={busy} onChange={(e) => setOnePageFit(e.target.checked)} /> Contenu concis pour une page</label>
      <Button disabled={busy || prompt.trim().length < 10 || quota?.remaining === 0} onClick={() => void run(() => prepare())}>{busy ? "Traitement en cours…" : "Générer mon CV"}</Button>
    </div>
    <div className={styles.controls}>
      <Button small variant="secondary" disabled={busy} onClick={() => inputRef.current?.click()}>Importer une sauvegarde JSON</Button>
      <Button small variant="secondary" disabled={busy} onClick={() => void run(exportJson)}>Sauvegarde JSON</Button>
      <input ref={inputRef} type="file" accept=".json,application/json" hidden onChange={(e) => {
        const file = e.target.files?.[0]; e.target.value = "";
        if (file) void run(async () => { if (file.size > 8000000) throw new Error("Le fichier dépasse 8 Mo."); await prepare(await file.text()); });
      }} />
    </div>
    <Modal size="xl" isOpen={!!proposal} onClose={() => { if (!busy) setProposal(null); }} title="Relire le contenu proposé">
      <p>Cette proposition remplacera les champs et sections qu’elle contient. Vérifiez les faits avant de l’appliquer.</p>
      {error && <Alert variant="error">{error}</Alert>}
      {proposal?.warnings?.map((warning) => <Alert key={warning}>{warning}</Alert>)}
      {preview && <CvPreviewStage label="Proposition" maxHeight="60vh"><CvDocument cv={preview} /></CvPreviewStage>}
      <div className={styles.controls}><Button disabled={busy} onClick={() => void run(apply)}>Appliquer et sauvegarder</Button>
        <Button variant="secondary" disabled={busy} onClick={() => setProposal(null)}>Conserver mon CV actuel</Button></div>
    </Modal>
  </section>;
}
