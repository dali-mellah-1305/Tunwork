"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { Spinner } from "@/components/ui/Spinner";
import styles from "./ProtectedRoute.module.css";

/**
 * Comme `ProtectedRoute`, mais exige en plus `role === "ADMIN"`. La vraie
 * protection reste cote backend (`get_current_admin`, 403) : ce garde-fou
 * cote client evite seulement d'afficher l'interface admin le temps qu'un
 * appel echoue, il ne remplace pas la verification serveur.
 */
export function AdminRoute({ children }: { children: ReactNode }) {
  const { isAuthenticated, isLoading, user } = useAuth();
  const router = useRouter();
  const isAdmin = user?.role === "ADMIN";

  useEffect(() => {
    if (isLoading) return;
    if (!isAuthenticated) {
      router.replace("/login");
      return;
    }
    if (!isAdmin) {
      router.replace("/dashboard");
    }
  }, [isLoading, isAuthenticated, isAdmin, router]);

  if (isLoading || !isAuthenticated || !isAdmin) {
    return (
      <div className={styles.loading}>
        <Spinner size={28} />
      </div>
    );
  }

  return <>{children}</>;
}
