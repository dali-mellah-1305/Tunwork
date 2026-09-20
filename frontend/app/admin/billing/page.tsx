"use client";
import { useState } from "react";
import { Tabs } from "@/components/ui/Tabs";
import { PlanAdmin } from "@/components/billing/PlanAdmin";
import { PromotionAdmin } from "@/components/billing/PromotionAdmin";
import { TransactionAdmin } from "@/components/billing/TransactionAdmin";
import styles from "@/components/billing/Billing.module.css";
export default function BillingAdminPage() {
  const [tab, setTab] = useState("plans");
  return <div className={styles.page}><h1>Abonnements et paiements</h1>
    <Tabs options={[{ value: "plans", label: "Packs" }, { value: "promotions", label: "Codes promotionnels" }, { value: "transactions", label: "Transactions" }]} value={tab} onChange={setTab} />
    {tab === "plans" ? <PlanAdmin /> : tab === "promotions" ? <PromotionAdmin /> : <TransactionAdmin />}
  </div>;
}
