"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import { Button } from "@/components/ui/Button";
import { Logo } from "@/components/ui/Logo";
import { Container } from "./Container";
import styles from "./Navbar.module.css";

export function Navbar() {
  const { isAuthenticated, isLoading, user, logout } = useAuth();
  const router = useRouter();

  async function handleLogout() {
    await logout();
    router.push("/");
  }

  return (
    <header className={styles.header}>
      <Container className={styles.inner}>
        <Logo />

        <nav className={styles.links} aria-label="Navigation principale">
          <Link href="/" className={styles.navLink}>
            Accueil
          </Link>
        </nav>

        <div className={styles.actions}>
          {!isLoading && isAuthenticated ? (
            <>
              {user?.role === "ADMIN" ? (
                <Link href="/admin">
                  <Button variant="ghost" small>
                    <span className={styles.desktopLabel}>Administration</span>
                    <span className={styles.mobileLabel}>Admin</span>
                  </Button>
                </Link>
              ) : null}
              <span className={styles.userChip}>{user?.full_name}</span>
              <Button variant="secondary" small onClick={handleLogout}>
                Se deconnecter
              </Button>
            </>
          ) : (
            <>
              <Link href="/login">
                <Button variant="ghost" small>
                  Connexion
                </Button>
              </Link>
              <Link href="/register">
                <Button variant="primary" small>
                  Inscription
                </Button>
              </Link>
            </>
          )}
        </div>
      </Container>
    </header>
  );
}
