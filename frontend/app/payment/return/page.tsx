"use client";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { BillingAuth } from "@/components/billing/BillingAuth";
import { PaymentResult } from "@/components/billing/PaymentResult";
import styles from "@/components/billing/Billing.module.css";
export default function ReturnPage() {
  return <Suspense fallback={<p>Chargement…</p>}><Content /></Suspense>;
}
function Content() {
  const params = useSearchParams();
  const id = params.get("transaction") ?? "";
  return <div className={styles.page}><BillingAuth returnTo={`/payment/return?transaction=${encodeURIComponent(id)}`}><PaymentResult id={id} /></BillingAuth></div>;
}
