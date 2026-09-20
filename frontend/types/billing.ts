export interface PlanInput {
  name: string; slug: string; description: string; price_millimes: number;
  currency: "TND"; duration_days: number; features: string[]; active: boolean;
  display_order: number; badge: string; discount_percent: number;
}
export interface Plan extends PlanInput { id: string; archived?: boolean }
export interface PromotionInput {
  code: string; active: boolean; kind: "percent" | "fixed"; value: number;
  starts_at: string | null; expires_at: string | null; max_uses: number | null; plan_ids: string[];
}
export interface Promotion extends PromotionInput { id: string; reserved_uses: number; paid_uses: number }
export interface Subscription {
  name: string; slug: string; status: "active" | "expired" | "cancelled";
  ends_at: string | null; previous_plan?: string;
}
export interface Quote {
  amount_millimes: number; discount_millimes: number; final_millimes: number; currency: "TND";
}
export type PaymentStatus = "CREATING" | "PENDING" | "REVIEW" | "PAID" | "FAILED" | "CANCELLED" | "REFUNDED";
export interface Payment extends Quote {
  id: string; user_id: number; plan_id: string; status: PaymentStatus; checkout_url?: string;
  plan: Pick<Plan, "name" | "slug" | "features" | "duration_days">;
  created_at: string; paid_at?: string; subscription?: Subscription;
  provider_payment_id?: string; review_reason?: string;
}
export interface Page<T> { items: T[]; total: number; page: number }
