export type UserRole = "USER" | "ADMIN";

export interface User {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  user: User;
  access_token: string;
  token_type: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
  password_confirm: string;
  accept_terms: boolean;
}

export interface ForgotPasswordPayload {
  email: string;
  new_password: string;
  new_password_confirm: string;
}

export interface ProfileUpdatePayload {
  full_name?: string;
  email?: string;
  current_password?: string;
  new_password?: string;
}

export interface ApiErrorBody {
  message: string;
  errors?: Record<string, string>;
}

export class ApiError extends Error {
  status: number;
  errors?: Record<string, string>;

  constructor(status: number, body: ApiErrorBody) {
    super(body.message);
    this.status = status;
    this.errors = body.errors;
  }
}
