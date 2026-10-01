import { apiClient } from "@/services/apiClient";
import type {
  AuthResponse,
  ForgotPasswordPayload,
  LoginPayload,
  ProfileUpdatePayload,
  RegisterPayload,
  User,
} from "@/types";

export const authService = {
  register: (payload: RegisterPayload) => apiClient.post<User>("/auth/register", payload),
  login: (payload: LoginPayload) => apiClient.post<AuthResponse>("/auth/login", payload),
  logout: () => apiClient.post<{ message: string }>("/auth/logout"),
  getCurrentUser: () => apiClient.get<User>("/auth/me"),
  updateProfile: (payload: ProfileUpdatePayload) => apiClient.patch<User>("/auth/me", payload),
  forgotPassword: (payload: ForgotPasswordPayload) =>
    apiClient.post<{ message: string }>("/auth/forgot-password", payload),
  requestPasswordReset: (email: string) =>
    apiClient.post<{ message: string }>("/auth/forgot-password/request", { email }),
};
