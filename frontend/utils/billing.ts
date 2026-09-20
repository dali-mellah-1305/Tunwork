import type { PaymentStatus } from "@/types/billing";

export const money = (millimes: number) => new Intl.NumberFormat("fr-TN", { style: "currency", currency: "TND", minimumFractionDigits: 3 }).format(millimes / 1000);
export const paymentLabels: Record<PaymentStatus, string> = {
  CREATING: "Création en cours", PENDING: "En attente", REVIEW: "Vérification nécessaire",
  PAID: "Payé", FAILED: "Paiement refusé", CANCELLED: "Paiement annulé ou expiré", REFUNDED: "Remboursé",
};
export const isOpenPayment = (status: PaymentStatus) => ["CREATING", "PENDING", "REVIEW"].includes(status);
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Authentication only resumes these billing routes, never an external URL. */
export function billingReturn(value: string | null): string | null {
  if (!value || !value.startsWith("/payment/") || value.includes("\\")) return null;
  const url = new URL(value, "https://tunwork.invalid");
  if (url.origin !== "https://tunwork.invalid") return null;
  if (url.pathname === "/payment/checkout" && uuid.test(url.searchParams.get("plan") ?? ""))
    return `/payment/checkout?plan=${url.searchParams.get("plan")}`;
  if (url.pathname === "/payment/return" && uuid.test(url.searchParams.get("transaction") ?? ""))
    return `/payment/return?transaction=${url.searchParams.get("transaction")}`;
  return null;
}
export function purchaseHref(planId: string, authenticated: boolean): string {
  const target = `/payment/checkout?plan=${encodeURIComponent(planId)}`;
  return authenticated ? target : `/login?next=${encodeURIComponent(target)}`;
}
export function checkoutKey(plan: string, promo: string): string {
  const storageKey = `billing-checkout:${plan}:${promo.trim().toUpperCase()}`;
  let key = sessionStorage.getItem(storageKey);
  if (!key) { key = crypto.randomUUID(); sessionStorage.setItem(storageKey, key); }
  return key;
}
export function clearCheckoutKeys() {
  Object.keys(sessionStorage).filter(key => key.startsWith("billing-checkout:")).forEach(key => sessionStorage.removeItem(key));
}
