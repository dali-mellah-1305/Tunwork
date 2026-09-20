"use client";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { BillingAuth } from "@/components/billing/BillingAuth";
import { Checkout } from "@/components/billing/Checkout";
import styles from "@/components/billing/Billing.module.css";
export default function CheckoutPage() {
  return <Suspense fallback={<p>Chargement…</p>}><Content /></Suspense>;
}
function Content() {
  const params = useSearchParams();
  const plan = params.get("plan") ?? "";
  return <div className={styles.page}><BillingAuth returnTo={`/payment/checkout?plan=${encodeURIComponent(plan)}`}><Checkout planId={plan} /></BillingAuth></div>;
}
