"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { AuthCard } from "@/components/auth/AuthCard";
import { PasswordStrength } from "@/components/auth/PasswordStrength";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { authService } from "@/services/auth";
import { ApiError } from "@/types";
import { validateForgotPasswordForm, type ForgotPasswordFormValues } from "@/utils/validation";

const INITIAL_VALUES: ForgotPasswordFormValues = {
  email: "",
  new_password: "",
  new_password_confirm: "",
};

export default function ForgotPasswordPage() {
  const router = useRouter();

  const [values, setValues] = useState<ForgotPasswordFormValues>(INITIAL_VALUES);
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [message, setMessage] = useState<string | null>(null);

  const errors = validateForgotPasswordForm(values);

  function updateField<K extends keyof ForgotPasswordFormValues>(field: K, value: ForgotPasswordFormValues[K]) {
    setValues((current) => ({ ...current, [field]: value }));
  }

  function markTouched(field: string) {
    setTouched((current) => ({ ...current, [field]: true }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const allTouched = Object.keys(values).reduce<Record<string, boolean>>((acc, key) => {
      acc[key] = true;
      return acc;
    }, {});
    setTouched(allTouched);

    if (Object.keys(errors).length > 0) {
      return;
    }

    setIsSubmitting(true);
    try {
      await authService.forgotPassword({ ...values, verification_code: code });
      router.push("/login?reset=1");
    } catch (error) {
      if (error instanceof ApiError) {
        setFormError(error.message);
      } else {
        setFormError("Une erreur est survenue. Merci de reessayer.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <AuthLayout>
      <AuthCard
        title="Mot de passe oublié"
        subtitle="Confirmez votre adresse email avec le code reçu, puis choisissez votre nouveau mot de passe."
        footer={
          <>
            <Link href="/login">Retour à la connexion</Link>
          </>
        }
      >
        <form onSubmit={handleSubmit} noValidate>
          {message ? <Alert variant="success">{message}</Alert> : null}
          {formError ? (
            <div style={{ marginBottom: 18 }}>
              <Alert variant="error">{formError}</Alert>
            </div>
          ) : null}

          <FormField label="Email" htmlFor="email" error={touched.email ? errors.email : undefined}>
            <Input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              placeholder="vous@exemple.com"
              value={values.email}
              invalid={touched.email && Boolean(errors.email)}
              onChange={(event) => updateField("email", event.target.value)}
              onBlur={() => markTouched("email")}
              disabled={isSubmitting}
            />
          </FormField>

          <Button type="button" variant="secondary" disabled={isSubmitting || !values.email} onClick={async () => {
            setIsSubmitting(true); setFormError(null);
            try { setMessage((await authService.requestPasswordReset(values.email)).message); }
            catch (error) { setFormError(error instanceof Error ? error.message : "L’envoi a échoué."); }
            finally { setIsSubmitting(false); }
          }}>Envoyer le code de vérification</Button>
          <FormField label="Code reçu par email" htmlFor="reset-code">
            <Input id="reset-code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code}
              onChange={(event) => setCode(event.target.value)} disabled={isSubmitting} />
          </FormField>
          <FormField
            label="Nouveau mot de passe"
            htmlFor="new_password"
            error={touched.new_password ? errors.new_password : undefined}
            hint={!touched.new_password ? "8 caractères minimum, avec au moins une lettre et un chiffre." : undefined}
          >
            <PasswordInput
              id="new_password"
              name="new_password"
              autoComplete="new-password"
              placeholder="••••••••"
              value={values.new_password}
              invalid={touched.new_password && Boolean(errors.new_password)}
              onChange={(event) => updateField("new_password", event.target.value)}
              onBlur={() => markTouched("new_password")}
              disabled={isSubmitting}
            />
            <PasswordStrength password={values.new_password} />
          </FormField>

          <FormField
            label="Confirmation du nouveau mot de passe"
            htmlFor="new_password_confirm"
            error={touched.new_password_confirm ? errors.new_password_confirm : undefined}
          >
            <PasswordInput
              id="new_password_confirm"
              name="new_password_confirm"
              autoComplete="new-password"
              placeholder="••••••••"
              value={values.new_password_confirm}
              invalid={touched.new_password_confirm && Boolean(errors.new_password_confirm)}
              onChange={(event) => updateField("new_password_confirm", event.target.value)}
              onBlur={() => markTouched("new_password_confirm")}
              disabled={isSubmitting}
            />
          </FormField>

          <Button type="submit" fullWidth isLoading={isSubmitting}>
            Réinitialiser le mot de passe
          </Button>
        </form>
      </AuthCard>
    </AuthLayout>
  );
}
