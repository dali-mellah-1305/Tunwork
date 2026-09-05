"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Container } from "@/components/layout/Container";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { Skeleton } from "@/components/ui/Skeleton";
import { useToast } from "@/hooks/useToast";
import { adminService } from "@/services/admin";
import { ApiError } from "@/types";
import type { User } from "@/types";
import styles from "./page.module.css";

function genericErrorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Une erreur est survenue. Merci de réessayer.";
}

export default function AdminProfilePage() {
  const { showToast } = useToast();

  const [profile, setProfile] = useState<User | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const [isSaving, setIsSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    adminService
      .getProfile()
      .then((result) => {
        if (cancelled) return;
        setProfile(result);
        setFullName(result.full_name);
        setEmail(result.email);
      })
      .catch((error) => {
        if (!cancelled) setLoadError(genericErrorMessage(error));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    if (newPassword && !currentPassword) {
      setFormError("Le mot de passe actuel est requis pour le modifier.");
      return;
    }

    setIsSaving(true);
    try {
      const updated = await adminService.updateProfile({
        full_name: fullName,
        email,
        ...(newPassword ? { current_password: currentPassword, new_password: newPassword } : {}),
      });
      setProfile(updated);
      setCurrentPassword("");
      setNewPassword("");
      showToast("Profil mis à jour.", "success");
    } catch (error) {
      setFormError(genericErrorMessage(error));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <h1 className={styles.title}>Mon profil</h1>
        <p className={styles.subtitle}>Consultez et modifiez vos informations d&rsquo;administrateur.</p>
      </div>

      {loadError ? (
        <Alert variant="error">{loadError}</Alert>
      ) : !profile ? (
        <div className={styles.form}>
          <Skeleton height={44} />
          <Skeleton height={44} />
          <Skeleton height={44} />
        </div>
      ) : (
        <form className={styles.form} onSubmit={handleSubmit} noValidate>
          {formError ? <Alert variant="error">{formError}</Alert> : null}

          <FormField label="Nom complet" htmlFor="full_name">
            <Input
              id="full_name"
              name="full_name"
              value={fullName}
              onChange={(event) => setFullName(event.target.value)}
              disabled={isSaving}
              required
            />
          </FormField>

          <FormField label="Email" htmlFor="email">
            <Input
              id="email"
              name="email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              disabled={isSaving}
              required
            />
          </FormField>

          <div className={styles.divider} />

          <p className={styles.sectionTitle}>Changer de mot de passe</p>
          <p className={styles.sectionHint}>Laissez vide pour conserver votre mot de passe actuel.</p>

          <FormField label="Mot de passe actuel" htmlFor="current_password">
            <PasswordInput
              id="current_password"
              name="current_password"
              autoComplete="current-password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              disabled={isSaving}
            />
          </FormField>

          <FormField
            label="Nouveau mot de passe"
            htmlFor="new_password"
            hint="8 caractères minimum, avec au moins une lettre et un chiffre."
          >
            <PasswordInput
              id="new_password"
              name="new_password"
              autoComplete="new-password"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              disabled={isSaving}
            />
          </FormField>

          <Button type="submit" isLoading={isSaving}>
            Enregistrer
          </Button>
        </form>
      )}
    </Container>
  );
}
