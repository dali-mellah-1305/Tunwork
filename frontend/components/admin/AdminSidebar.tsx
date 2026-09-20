"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Select } from "@/components/ui/Select";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { adminService } from "@/services/admin";
import styles from "./AdminSidebar.module.css";

// Sondage large : un compteur de notifications non lues n'a pas besoin d'etre
// temps reel, seulement de ne pas rester fige pendant toute une session admin.
const UNREAD_NOTIFICATIONS_POLL_MS = 30000;

const NAV_ITEMS = [
  { href: "/admin/billing", label: "Abonnements et paiements", icon: <span aria-hidden="true">◇</span> },
  {
    href: "/admin",
    label: "Dashboard",
    icon: (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <rect x="3" y="3" width="6" height="6" rx="1" stroke="currentColor" strokeWidth="1.5" />
        <rect x="11" y="3" width="6" height="6" rx="1" stroke="currentColor" strokeWidth="1.5" />
        <rect x="3" y="11" width="6" height="6" rx="1" stroke="currentColor" strokeWidth="1.5" />
        <rect x="11" y="11" width="6" height="6" rx="1" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    ),
  },
  {
    href: "/admin/profile",
    label: "Mon profil",
    icon: (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <circle cx="10" cy="7" r="3" stroke="currentColor" strokeWidth="1.5" />
        <path d="M4 16.5c1.2-2.8 3.6-4.5 6-4.5s4.8 1.7 6 4.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    href: "/admin/users",
    label: "Utilisateurs",
    icon: (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <circle cx="7" cy="6.5" r="2.5" stroke="currentColor" strokeWidth="1.5" />
        <path d="M2.5 16c0.8-2.3 2.4-3.6 4.5-3.6s3.7 1.3 4.5 3.6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <circle cx="14" cy="7" r="2" stroke="currentColor" strokeWidth="1.5" />
        <path d="M12.5 12.7c1.7 0.3 2.9 1.5 3.5 3.3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    href: "/admin/ai-usage",
    label: "Consommation IA",
    icon: (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <path
          d="M10 2.5v3M10 14.5v3M2.5 10h3M14.5 10h3M4.6 4.6l2.1 2.1M13.3 13.3l2.1 2.1M4.6 15.4l2.1-2.1M13.3 6.7l2.1-2.1"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
        <circle cx="10" cy="10" r="2.5" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    ),
  },
  {
    href: "/admin/scraping",
    label: "Web Scraping",
    icon: (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <circle cx="10" cy="10" r="6.5" stroke="currentColor" strokeWidth="1.5" />
        <path d="M10 6.5v7M6.5 10h7" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    href: "/admin/jobs",
    label: "Offres d'emploi",
    icon: (
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <rect x="3" y="6.5" width="14" height="9.5" rx="1.5" stroke="currentColor" strokeWidth="1.5" />
        <path d="M7 6.5V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v1.5" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    ),
  },
];

function isActive(pathname: string, href: string): boolean {
  return href === "/admin" ? pathname === "/admin" : pathname.startsWith(href);
}

export function AdminSidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { logout } = useAuth();
  const activeHref = NAV_ITEMS.find((item) => isActive(pathname, item.href))?.href ?? NAV_ITEMS[0].href;

  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    let cancelled = false;

    function refresh() {
      adminService
        .listNotifications(1, 1, true)
        .then((result) => {
          if (!cancelled) setUnreadCount(result.unread_count);
        })
        .catch(() => {
          // Le badge est une commodite : un echec ponctuel ne doit pas
          // perturber la navigation admin.
        });
    }

    refresh();
    const interval = window.setInterval(refresh, UNREAD_NOTIFICATIONS_POLL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(interval);
    };
  }, []);

  async function handleLogout() {
    await logout();
    router.push("/");
  }

  function navLink(item: (typeof NAV_ITEMS)[number]) {
    const active = isActive(pathname, item.href);
    const showBadge = item.href === "/admin/scraping" && unreadCount > 0;
    return (
      <Link
        key={item.href}
        href={item.href}
        className={[styles.navItem, active ? styles.active : ""].filter(Boolean).join(" ")}
        aria-current={active ? "page" : undefined}
      >
        <span className={styles.icon}>{item.icon}</span>
        {item.label}
        {showBadge ? (
          <span className={styles.badge} aria-label={`${unreadCount} notification(s) non lue(s)`}>
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        ) : null}
      </Link>
    );
  }

  return (
    <nav className={styles.sidebar} aria-label="Navigation de l'administration">
      <div className={styles.desktopNav}>
        <span className={styles.title}>Administration</span>
        {NAV_ITEMS.map(navLink)}
        <div className={styles.footer}>
          <Button fullWidth small variant="secondary" onClick={handleLogout}>
            Se déconnecter
          </Button>
        </div>
      </div>

      <div className={styles.mobileNav}>
        <label htmlFor="admin-navigation">Navigation de l’administration</label>
        <Select id="admin-navigation" value={activeHref} onChange={(event) => router.push(event.target.value)}>
          {NAV_ITEMS.map(item => <option key={item.href} value={item.href}>{item.label}</option>)}
        </Select>
      </div>
    </nav>
  );
}
