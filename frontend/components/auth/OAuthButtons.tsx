"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { FormField } from "@/components/ui/FormField";
import { apiClient } from "@/services/apiClient";
import styles from "./OAuthButtons.module.css";

export type ProfileType = "professional" | "student";

export function OAuthButtons({ profileType, onProfileChange, next, error }: {
  profileType: ProfileType; onProfileChange: (value: ProfileType) => void;
  next?: string | null; error?: string | null;
}) {
  const [providers, setProviders] = useState<{ google: boolean; github: boolean } | null>(null);
  const [loading, setLoading] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    apiClient.get<{ google: boolean; github: boolean }>("/auth/oauth/providers")
      .then((value) => { if (active) setProviders(value); })
      .catch(() => { if (active) setFailure("Les connexions Google et GitHub sont temporairement indisponibles."); });
    return () => { active = false; };
  }, []);

  async function start(provider: "google" | "github") {
    setLoading(provider); setFailure(null);
    try {
      const result = await apiClient.post<{ authorization_url: string }>(`/auth/oauth/${provider}/start`, {
        profile_type: profileType, next,
      });
      window.location.assign(result.authorization_url);
    } catch (err) {
      setFailure(err instanceof Error ? err.message : "La connexion a échoué. Réessayez.");
      setLoading(null);
    }
  }

  return <div className={styles.root}>
    <FormField label="Type de profil" htmlFor="auth-profile-type">
      <select id="auth-profile-type" className={styles.select} value={profileType}
        onChange={(event) => onProfileChange(event.target.value as ProfileType)} disabled={Boolean(loading)}>
        <option value="professional">Professionnel</option><option value="student">Étudiant</option>
      </select>
    </FormField>
    {error || failure ? <Alert variant="error">{failure || error}</Alert> : null}
    <Button type="button" variant="secondary" fullWidth onClick={() => start("google")}
      isLoading={loading === "google"} disabled={!providers?.google || Boolean(loading)}>
      Continuer avec Google
    </Button>
    {profileType === "student" ? <Button type="button" variant="secondary" fullWidth onClick={() => start("github")}
      isLoading={loading === "github"} disabled={!providers?.github || Boolean(loading)}>
      Continuer avec GitHub
    </Button> : null}
    {providers && (!providers.google || (profileType === "student" && !providers.github)) ?
      <p className={styles.hint}>Les fournisseurs désactivés ne sont pas encore configurés.</p> : null}
    <p className={styles.hint}>Ou continuer avec votre email</p>
  </div>;
}
