import { apiClient } from "@/services/apiClient";
import type { AuthResponse, LoginPayload, RegisterPayload, User } from "@/types";

export const authService = {
  register: (payload: RegisterPayload) => apiClient.post<User>("/auth/register", payload),
  login: (payload: LoginPayload) => apiClient.post<AuthResponse>("/auth/login", payload),
  logout: () => apiClient.post<{ message: string }>("/auth/logout"),
  getCurrentUser: () => apiClient.get<User>("/auth/me"),
};
