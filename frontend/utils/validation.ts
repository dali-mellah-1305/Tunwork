const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function isValidEmail(value: string): boolean {
  return EMAIL_RE.test(value.trim());
}

export interface PasswordStrength {
  score: 0 | 1 | 2 | 3;
  label: "Faible" | "Moyen" | "Fort";
}

/** Doit rester coherent avec la regle serveur : >= 8 caracteres, >= 1 lettre, >= 1 chiffre. */
export function isValidPassword(value: string): boolean {
  return value.length >= 8 && /[A-Za-z]/.test(value) && /\d/.test(value);
}

export function getPasswordStrength(value: string): PasswordStrength {
  let score = 0;
  if (value.length >= 8) score += 1;
  if (/[A-Za-z]/.test(value) && /\d/.test(value)) score += 1;
  if (value.length >= 12 && /[^A-Za-z0-9]/.test(value)) score += 1;

  if (score >= 3) return { score: 3, label: "Fort" };
  if (score === 2) return { score: 2, label: "Moyen" };
  return { score: score as 0 | 1, label: "Faible" };
}

export interface RegisterFormValues {
  full_name: string;
  email: string;
  password: string;
  password_confirm: string;
  accept_terms: boolean;
}

export function validateRegisterForm(values: RegisterFormValues): Record<string, string> {
  const errors: Record<string, string> = {};

  if (values.full_name.trim().length < 2) {
    errors.full_name = "Le nom complet doit contenir au moins 2 caracteres.";
  }
  if (!isValidEmail(values.email)) {
    errors.email = "Adresse email invalide.";
  }
  if (!isValidPassword(values.password)) {
    errors.password = "8 caracteres minimum, avec au moins une lettre et un chiffre.";
  }
  if (values.password_confirm !== values.password) {
    errors.password_confirm = "Les mots de passe ne correspondent pas.";
  }
  if (!values.accept_terms) {
    errors.accept_terms = "Vous devez accepter les conditions d'utilisation.";
  }

  return errors;
}

export function validateLoginForm(values: { email: string; password: string }): Record<string, string> {
  const errors: Record<string, string> = {};

  if (!isValidEmail(values.email)) {
    errors.email = "Adresse email invalide.";
  }
  if (values.password.length === 0) {
    errors.password = "Le mot de passe est requis.";
  }

  return errors;
}

export interface ForgotPasswordFormValues {
  email: string;
  new_password: string;
  new_password_confirm: string;
}

export function validateForgotPasswordForm(values: ForgotPasswordFormValues): Record<string, string> {
  const errors: Record<string, string> = {};

  if (!isValidEmail(values.email)) {
    errors.email = "Adresse email invalide.";
  }
  if (!isValidPassword(values.new_password)) {
    errors.new_password = "8 caracteres minimum, avec au moins une lettre et un chiffre.";
  }
  if (values.new_password_confirm !== values.new_password) {
    errors.new_password_confirm = "Les mots de passe ne correspondent pas.";
  }

  return errors;
}
