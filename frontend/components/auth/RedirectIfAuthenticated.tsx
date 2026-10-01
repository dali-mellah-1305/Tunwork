"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { Spinner } from "@/components/ui/Spinner";
import styles from "./ProtectedRoute.module.css";

/**
 * Envoie un utilisateur deja connecte vers son interface (meme destination que
 * la page de connexion : /admin pour un admin, sinon /dashboard) au lieu de la
 * page publique. Tant que la session est en cours de verification, `children`
 * reste affiche : un visiteur non connecte voit la page tout de suite (et son
 * contenu reste dans le HTML serveur) ; le remplacer par un spinner le
 * retarderait a chaque visite.
 */
export function RedirectIfAuthenticated({ children }: { children: ReactNode }) {
  const { isAuthenticated, isLoading, user } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace(user?.role === "ADMIN" ? "/admin" : "/dashboard");
    }
  }, [isLoading, isAuthenticated, user, router]);

  if (!isLoading && isAuthenticated) {
    return (
      <div className={styles.loading}>
        <Spinner size={28} />
      </div>
    );
  }

  return <>{children}</>;
}
