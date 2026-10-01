"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { AuthCard } from "@/components/auth/AuthCard";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { Checkbox } from "@/components/ui/Checkbox";
import { FormField } from "@/components/ui/FormField";
import { apiClient } from "@/services/apiClient";

interface Pending {
  provider: string; full_name: string; email: string | null;
  profile_type: "professional" | "student"; needs_link: boolean;
}

export default function CompleteOAuthPage() {
  const [pending, setPending] = useState<Pending | null>(null);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [terms, setTerms] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function load() {
    const value = await apiClient.get<Pending>("/auth/oauth/pending");
    setPending(value); setName(value.full_name); setEmail(value.email || "");
  }
  useEffect(() => { load().catch((err: Error) => setError(err.message)); }, []);

  async function run(action: () => Promise<void>) {
    setBusy(true); setError(null); setMessage(null);
    try { await action(); } catch (err) { setError(err instanceof Error ? err.message : "Une erreur est survenue."); }
    finally { setBusy(false); }
  }
  function complete(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      const result = await apiClient.post<{ redirect_url: string }>("/auth/oauth/complete", {
        full_name: name, accept_terms: terms, password: password || undefined,
      });
      window.location.assign(result.redirect_url);
    });
  }
  return <AuthLayout><AuthCard title="Finaliser votre connexion" subtitle="Vérifiez vos informations pour accéder à TunWork."
    footer={<Link href="/login">Recommencer la connexion</Link>}>
    {error ? <Alert variant="error">{error}</Alert> : null}
    {message ? <Alert variant="success">{message}</Alert> : null}
    {!pending && !error ? <p>Chargement…</p> : null}
    {pending ? <>
      <p>Profil : {pending.profile_type === "student" ? "Étudiant" : "Professionnel"}</p>
      {!pending.email ? <div>
        <p>Votre compte {pending.provider === "github" ? "GitHub" : "Google"} ne fournit pas d’adresse email vérifiée. Complétez et confirmez votre adresse pour continuer.</p>
        <FormField label="Adresse email" htmlFor="oauth-email"><Input id="oauth-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} disabled={busy} /></FormField>
        <Button type="button" variant="secondary" disabled={busy || !email} onClick={() => run(async () => {
          const result = await apiClient.post<{ message: string }>("/auth/oauth/email/request", { email }); setMessage(result.message);
        })}>Envoyer le code</Button>
        <FormField label="Code reçu par email" htmlFor="oauth-code"><Input id="oauth-code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} disabled={busy} /></FormField>
        <Button type="button" disabled={busy || code.length !== 6} onClick={() => run(async () => {
          await apiClient.post("/auth/oauth/email/confirm", { email, code }); await load();
        })}>Confirmer mon email</Button>
      </div> : <form onSubmit={complete}>
        <p>{pending.email}</p>
        {pending.needs_link ? <>
          <p>Un compte utilise déjà cette adresse. Confirmez son rattachement avec votre mot de passe TunWork.</p>
          <FormField label="Mot de passe TunWork" htmlFor="oauth-password"><PasswordInput id="oauth-password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} disabled={busy} /></FormField>
          <p>Sans mot de passe, <Link href="/login" target="_blank" rel="noopener noreferrer">connectez-vous avec votre méthode habituelle dans un nouvel onglet</Link>, puis revenez confirmer ici.</p>
        </> : <>
          <FormField label="Nom complet" htmlFor="oauth-name"><Input id="oauth-name" autoComplete="name" minLength={2} maxLength={120} required value={name} onChange={(e) => setName(e.target.value)} disabled={busy} /></FormField>
          <Checkbox id="oauth-terms" checked={terms} onChange={(e) => setTerms(e.target.checked)} disabled={busy} label="J’accepte les conditions d’utilisation" />
        </>}
        <Button type="submit" fullWidth isLoading={busy} disabled={!pending.needs_link && (!terms || name.trim().length < 2)}>
          {pending.needs_link ? "Rattacher et me connecter" : "Créer mon compte"}
        </Button>
      </form>}
    </> : null}
  </AuthCard></AuthLayout>;
}
