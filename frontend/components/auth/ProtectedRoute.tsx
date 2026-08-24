"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { Spinner } from "@/components/ui/Spinner";
import styles from "./ProtectedRoute.module.css";

/**
 * Protege une sous-arborescence de routes cote client : redirige vers /login
 * tant que la session n'est pas authentifiee. Aucune verification cote
 * serveur (pas de middleware) : coherent avec le reste du projet, ou
 * `useAuth()` est deja la seule source de verite sur la session.
 */
export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.replace("/login");
    }
  }, [isLoading, isAuthenticated, router]);

  if (isLoading || !isAuthenticated) {
    return (
      <div className={styles.loading}>
        <Spinner size={28} />
      </div>
    );
  }

  return <>{children}</>;
}
