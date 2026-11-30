"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Tabs } from "@/components/ui/Tabs";
import { Button } from "@/components/ui/Button";
import { cvService } from "@/services/cv";
import { useToast } from "@/hooks/useToast";
import { ApiError } from "@/types";
import styles from "./DashboardSidebar.module.css";
import { CurrentPlan } from "@/components/billing/CurrentPlan";

const NAV_ITEMS = [
  {
    href: "/dashboard",
    label: "Mes CV",
    icon: (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <path
          d="M5 3.5h6.5L15 7v9a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V4.5a1 1 0 0 1 1-1Z"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinejoin="round"
        />
        <path d="M11.5 3.5V6a1 1 0 0 0 1 1H15" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
        <path d="M6.5 10.5h6M6.5 13h4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    href: "/dashboard/jobs",
    label: "Offres recommandées",
    icon: (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <rect x="3" y="6.5" width="14" height="9" rx="1.5" stroke="currentColor" strokeWidth="1.5" />
        <path d="M7 6.5V5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 13 5v1.5" stroke="currentColor" strokeWidth="1.5" />
        <path d="M3 10.5h14" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    ),
  },
  {
    href: "/dashboard/letters",
    label: "Lettres de motivation",
    icon: (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <rect x="3" y="4.5" width="14" height="11" rx="1.5" stroke="currentColor" strokeWidth="1.5" />
        <path d="m3.5 5.5 6.5 5 6.5-5" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    href: "/dashboard/profile",
    label: "Mon profil",
    icon: (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <circle cx="10" cy="7" r="3" stroke="currentColor" strokeWidth="1.5" />
        <path d="M4 16.5c1.2-2.8 3.6-4.5 6-4.5s4.8 1.7 6 4.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
  },
];

NAV_ITEMS.push({ href: "/dashboard/subscription", label: "Abonnement", icon: <span aria-hidden="true">◇</span> });
const [MES_CV_ITEM, OFFRES_ITEM, LETTERS_ITEM, PROFILE_ITEM, SUBSCRIPTION_ITEM] = NAV_ITEMS;

function genericErrorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Une erreur est survenue. Merci de réessayer.";
}

function isActive(pathname: string, href: string): boolean {
  return href === "/dashboard" ? pathname === "/dashboard" : pathname.startsWith(href);
}

export function DashboardSidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { showToast } = useToast();
  const activeHref = NAV_ITEMS.find((item) => isActive(pathname, item.href))?.href ?? NAV_ITEMS[0].href;

  const [isCreating, setIsCreating] = useState(false);

  async function handleCreate() {
    setIsCreating(true);
    try {
      const cv = await cvService.create();
      router.push(`/dashboard/${cv.id}`);
    } catch (error) {
      showToast(genericErrorMessage(error), "error");
      setIsCreating(false);
    }
  }

  function navLink(item: (typeof NAV_ITEMS)[number]) {
    const active = isActive(pathname, item.href);
    return (
      <Link
        key={item.href}
        href={item.href}
        className={[styles.navItem, active ? styles.active : ""].filter(Boolean).join(" ")}
        aria-current={active ? "page" : undefined}
      >
        <span className={styles.icon}>{item.icon}</span>
        {item.label}
      </Link>
    );
  }

  const actions = (
    <div className={styles.actions}>
      <Button fullWidth small onClick={handleCreate} isLoading={isCreating}>
        + Créer un nouveau CV
      </Button>
      <Link href="/cv/import">
        <Button fullWidth small variant="secondary">
          Importer mon ancien CV
        </Button>
      </Link>
    </div>
  );

  return (
    <nav className={styles.sidebar} aria-label="Navigation du tableau de bord">
      <div className={styles.desktopNav}>
        {navLink(MES_CV_ITEM)}
        {actions}
        {navLink(OFFRES_ITEM)}
        {navLink(LETTERS_ITEM)}
        {navLink(PROFILE_ITEM)}
        {navLink(SUBSCRIPTION_ITEM)}
      </div>

      <div className={styles.mobileNav}>
        <Tabs
          options={NAV_ITEMS.map((item) => ({ value: item.href, label: item.label }))}
          value={activeHref}
          onChange={(value) => router.push(value)}
        />
        {actions}
      </div>
      <CurrentPlan />
    </nav>
  );
}
