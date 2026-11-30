"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { AuthCard } from "@/components/auth/AuthCard";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/types";
import { validateLoginForm } from "@/utils/validation";
import { billingReturn } from "@/utils/billing";
import { letterReturn } from "@/utils/coverLetter";
import { OAuthButtons, type ProfileType } from "@/components/auth/OAuthButtons";

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginForm />
    </Suspense>
  );
}

function LoginForm() {
  const { login } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const resume = billingReturn(searchParams.get("next")) ?? letterReturn(searchParams.get("next"));
  const justRegistered = searchParams.get("registered") === "1";
  const justResetPassword = searchParams.get("reset") === "1";

  const [values, setValues] = useState({ email: "", password: "" });
  const [profileType, setProfileType] = useState<ProfileType>("professional");
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const errors = validateLoginForm(values);

  function markTouched(field: string) {
    setTouched((current) => ({ ...current, [field]: true }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    setTouched({ email: true, password: true });

    if (Object.keys(errors).length > 0) {
      return;
    }

    setIsSubmitting(true);
    try {
      const user = await login(values);
      router.push(resume ?? (user.role === "ADMIN" ? "/admin" : "/dashboard"));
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
        title="Se connecter"
        subtitle="Accédez à votre espace pour continuer votre CV."
        footer={
          <>
            Pas encore de compte ? <Link href={resume ? `/register?next=${encodeURIComponent(resume)}` : "/register"}>Créer un compte</Link>
            <div style={{ marginTop: 8 }}>
              <Link href="/forgot-password">Mot de passe oublié ?</Link>
            </div>
          </>
        }
      >
        <OAuthButtons profileType={profileType} onProfileChange={setProfileType} next={resume} error={searchParams.get("oauth_error")} />
        <form onSubmit={handleSubmit} noValidate>
          {justRegistered && !formError ? (
            <div style={{ marginBottom: 18 }}>
              <Alert variant="success">Compte créé avec succès. Vous pouvez maintenant vous connecter.</Alert>
            </div>
          ) : null}

          {justResetPassword && !formError ? (
            <div style={{ marginBottom: 18 }}>
              <Alert variant="success">Mot de passe réinitialisé avec succès. Vous pouvez maintenant vous connecter.</Alert>
            </div>
          ) : null}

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
              onChange={(event) => setValues((current) => ({ ...current, email: event.target.value }))}
              onBlur={() => markTouched("email")}
              disabled={isSubmitting}
            />
          </FormField>

          <FormField
            label="Mot de passe"
            htmlFor="password"
            error={touched.password ? errors.password : undefined}
          >
            <PasswordInput
              id="password"
              name="password"
              autoComplete="current-password"
              placeholder="••••••••"
              value={values.password}
              invalid={touched.password && Boolean(errors.password)}
              onChange={(event) => setValues((current) => ({ ...current, password: event.target.value }))}
              onBlur={() => markTouched("password")}
              disabled={isSubmitting}
            />
          </FormField>

          <Button type="submit" fullWidth isLoading={isSubmitting}>
            Se connecter
          </Button>
        </form>
      </AuthCard>
    </AuthLayout>
  );
}
