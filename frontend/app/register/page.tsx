"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";
import { billingReturn } from "@/utils/billing";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { AuthCard } from "@/components/auth/AuthCard";
import { PasswordStrength } from "@/components/auth/PasswordStrength";
import { OAuthButtons, type ProfileType } from "@/components/auth/OAuthButtons";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { Checkbox } from "@/components/ui/Checkbox";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/types";
import { validateRegisterForm, type RegisterFormValues } from "@/utils/validation";

const INITIAL_VALUES: RegisterFormValues = {
  full_name: "",
  email: "",
  password: "",
  password_confirm: "",
  accept_terms: false,
};

export default function RegisterPage() {
  return <Suspense fallback={null}><RegisterForm /></Suspense>;
}

function RegisterForm() {
  const { register } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const resume = billingReturn(searchParams.get("next"));

  const [values, setValues] = useState<RegisterFormValues>(INITIAL_VALUES);
  const [profileType, setProfileType] = useState<ProfileType>("professional");
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const errors = validateRegisterForm(values);

  function updateField<K extends keyof RegisterFormValues>(field: K, value: RegisterFormValues[K]) {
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
      await register({ ...values, profile_type: profileType });
      router.push(`/login?registered=1${resume ? `&next=${encodeURIComponent(resume)}` : ""}`);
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
        title="Créer un compte"
        subtitle="Générez votre premier CV optimisé en quelques minutes."
        footer={
          <>
            Déjà un compte ? <Link href={resume ? `/login?next=${encodeURIComponent(resume)}` : "/login"}>Se connecter</Link>
          </>
        }
      >
        <OAuthButtons profileType={profileType} onProfileChange={setProfileType} next={resume} />
        <form onSubmit={handleSubmit} noValidate>
          {formError ? (
            <div style={{ marginBottom: 18 }}>
              <Alert variant="error">{formError}</Alert>
            </div>
          ) : null}

          <FormField
            label="Nom complet"
            htmlFor="full_name"
            error={touched.full_name ? errors.full_name : undefined}
          >
            <Input
              id="full_name"
              name="full_name"
              type="text"
              autoComplete="name"
              placeholder="Camille Moreau"
              value={values.full_name}
              invalid={touched.full_name && Boolean(errors.full_name)}
              onChange={(event) => updateField("full_name", event.target.value)}
              onBlur={() => markTouched("full_name")}
              disabled={isSubmitting}
            />
          </FormField>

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

          <FormField
            label="Mot de passe"
            htmlFor="password"
            error={touched.password ? errors.password : undefined}
            hint={!touched.password ? "8 caractères minimum, avec au moins une lettre et un chiffre." : undefined}
          >
            <PasswordInput
              id="password"
              name="password"
              autoComplete="new-password"
              placeholder="••••••••"
              value={values.password}
              invalid={touched.password && Boolean(errors.password)}
              onChange={(event) => updateField("password", event.target.value)}
              onBlur={() => markTouched("password")}
              disabled={isSubmitting}
            />
            <PasswordStrength password={values.password} />
          </FormField>

          <FormField
            label="Confirmation du mot de passe"
            htmlFor="password_confirm"
            error={touched.password_confirm ? errors.password_confirm : undefined}
          >
            <PasswordInput
              id="password_confirm"
              name="password_confirm"
              autoComplete="new-password"
              placeholder="••••••••"
              value={values.password_confirm}
              invalid={touched.password_confirm && Boolean(errors.password_confirm)}
              onChange={(event) => updateField("password_confirm", event.target.value)}
              onBlur={() => markTouched("password_confirm")}
              disabled={isSubmitting}
            />
          </FormField>

          <Checkbox
            id="accept_terms"
            name="accept_terms"
            checked={values.accept_terms}
            onChange={(event) => updateField("accept_terms", event.target.checked)}
            onBlur={() => markTouched("accept_terms")}
            disabled={isSubmitting}
            label={
              <>
                J&apos;accepte les <a href="#conditions">conditions d&apos;utilisation</a>
              </>
            }
          />
          {touched.accept_terms && errors.accept_terms ? (
            <span style={{ fontSize: 13, color: "var(--color-danger)", marginTop: -10 }} role="alert">
              {errors.accept_terms}
            </span>
          ) : null}

          <Button type="submit" fullWidth isLoading={isSubmitting}>
            Créer mon compte
          </Button>
        </form>
      </AuthCard>
    </AuthLayout>
  );
}
