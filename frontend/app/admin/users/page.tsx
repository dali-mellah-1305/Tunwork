"use client";

import { useEffect, useState } from "react";
import { Container } from "@/components/layout/Container";
import { Input } from "@/components/ui/Input";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import { Skeleton } from "@/components/ui/Skeleton";
import { EmptyState } from "@/components/dashboard/EmptyState";
import { adminService } from "@/services/admin";
import { ApiError } from "@/types";
import type { User } from "@/types";
import styles from "./page.module.css";

const PAGE_SIZE = 20;
const SEARCH_DEBOUNCE_MS = 300;

function genericErrorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Une erreur est survenue. Merci de réessayer.";
}

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit", year: "numeric" });
}

export default function AdminUsersPage() {
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);

  const [items, setItems] = useState<User[] | null>(null);
  const [total, setTotal] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Debounce : evite une requete a chaque frappe.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSearch(searchInput.trim());
      setPage(1);
    }, SEARCH_DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    let cancelled = false;
    setItems(null);
    setLoadError(null);
    adminService
      .listUsers(page, PAGE_SIZE, search || undefined)
      .then((result) => {
        if (cancelled) return;
        setItems(result.items);
        setTotal(result.total);
      })
      .catch((error) => {
        if (!cancelled) setLoadError(genericErrorMessage(error));
      });
    return () => {
      cancelled = true;
    };
  }, [page, search]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <div>
          <h1 className={styles.title}>Utilisateurs</h1>
          <p className={styles.subtitle}>{total} compte{total > 1 ? "s" : ""} enregistré{total > 1 ? "s" : ""}.</p>
        </div>
        <Input
          type="search"
          placeholder="Rechercher par nom ou email…"
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
          className={styles.search}
          aria-label="Rechercher un utilisateur"
        />
      </div>

      {loadError ? (
        <Alert variant="error">{loadError}</Alert>
      ) : items === null ? (
        <div className={styles.tableWrap}>
          <Skeleton height={220} />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title={search ? "Aucun utilisateur ne correspond à cette recherche." : "Aucun utilisateur pour le moment."}
          description={search ? "Essayez un autre nom ou une autre adresse email." : "Les comptes créés apparaîtront ici."}
        />
      ) : (
        <>
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Nom</th>
                  <th>Email</th>
                  <th>Rôle</th>
                  <th>Créé le</th>
                  <th>Statut</th>
                </tr>
              </thead>
              <tbody>
                {items.map((user) => (
                  <tr key={user.id}>
                    <td>{user.id}</td>
                    <td>{user.full_name}</td>
                    <td>{user.email}</td>
                    <td>
                      <span className={[styles.roleBadge, user.role === "ADMIN" ? styles.roleAdmin : ""].join(" ")}>
                        {user.role}
                      </span>
                    </td>
                    <td>{formatDate(user.created_at)}</td>
                    <td>
                      <span className={[styles.statusBadge, user.is_active ? styles.statusActive : styles.statusInactive].join(" ")}>
                        {user.is_active ? "Actif" : "Désactivé"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 ? (
            <div className={styles.pagination}>
              <Button variant="secondary" small disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                Précédent
              </Button>
              <span className={styles.pageInfo}>
                Page {page} / {totalPages}
              </span>
              <Button variant="secondary" small disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
                Suivant
              </Button>
            </div>
          ) : null}
        </>
      )}
    </Container>
  );
}
