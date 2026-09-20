import { apiClient } from "./apiClient";
import type { Page, Payment, Plan, PlanInput, Promotion, PromotionInput, Quote, Subscription } from "@/types/billing";

const csrf = { headers: { "X-Billing-Request": "1" } };
function planPayload(data: PlanInput): PlanInput {
  const { name, slug, description, price_millimes, currency, duration_days, features, active, display_order, badge, discount_percent } = data;
  return { name, slug, description, price_millimes, currency, duration_days, features: features.map(x => x.trim()).filter(Boolean), active, display_order, badge, discount_percent };
}
function promotionPayload(data: PromotionInput): PromotionInput {
  const { code, active, kind, value, starts_at, expires_at, max_uses, plan_ids } = data;
  return { code, active, kind, value, starts_at, expires_at, max_uses, plan_ids };
}
export const billingService = {
  plans: () => apiClient.get<Plan[]>("/billing/plans"),
  subscription: () => apiClient.get<Subscription>("/billing/subscription"),
  quote: (plan_id: string, promo_code: string) => apiClient.post<Quote>("/billing/quote", { plan_id, promo_code }, csrf),
  checkout: (plan_id: string, promo_code: string, idempotency_key: string) =>
    apiClient.post<Payment>("/billing/checkout", { plan_id, promo_code, idempotency_key }, csrf, 25000),
  transactions: (page = 1) => apiClient.get<Page<Payment>>(`/billing/transactions?page=${page}`),
  transaction: (id: string) => apiClient.get<Payment>(`/billing/transactions/${encodeURIComponent(id)}`),
  verify: (id: string) => apiClient.post<Payment>(`/billing/transactions/${encodeURIComponent(id)}/verify`, {}, csrf),
};
export const adminBillingService = {
  plans: () => apiClient.get<Plan[]>("/admin/billing/plans"),
  savePlan: (data: PlanInput, id?: string) => id
    ? apiClient.put<Plan>(`/admin/billing/plans/${id}`, planPayload(data), csrf)
    : apiClient.post<Plan>("/admin/billing/plans", planPayload(data), csrf),
  archivePlan: (id: string) => apiClient.delete(`/admin/billing/plans/${id}`, csrf),
  promotions: (page = 1) => apiClient.get<Page<Promotion>>(`/admin/billing/promotions?page=${page}`),
  savePromotion: (data: PromotionInput, id?: string) => id
    ? apiClient.put<Promotion>(`/admin/billing/promotions/${id}`, promotionPayload(data), csrf)
    : apiClient.post<Promotion>("/admin/billing/promotions", promotionPayload(data), csrf),
  generateCode: () => apiClient.post<{ code: string }>("/admin/billing/promotions/generate-code", {}, csrf),
  transactions: (page = 1) => apiClient.get<Page<Payment>>(`/admin/billing/transactions?page=${page}`),
  recover: (id: string, payment_id: string) => apiClient.post<Payment>(`/admin/billing/transactions/${id}/recover`, { payment_id }, csrf),
};
