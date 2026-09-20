"use client";
import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
export function BillingAuth({ children, returnTo }: { children: ReactNode; returnTo: string }) {
  const { isAuthenticated, isLoading } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (!isLoading && !isAuthenticated) router.replace(`/login?next=${encodeURIComponent(returnTo)}`);
  }, [isLoading, isAuthenticated, returnTo, router]);
  return isLoading || !isAuthenticated ? <p role="status">Vérification de votre connexion…</p> : <>{children}</>;
}
