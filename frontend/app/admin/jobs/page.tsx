"use client";

import { useEffect, useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Menu } from "@/components/ui/Menu";
import { Modal } from "@/components/ui/Modal";
import { Pagination } from "@/components/ui/Pagination";
import { Select } from "@/components/ui/Select";
import { Skeleton } from "@/components/ui/Skeleton";
import { Textarea } from "@/components/ui/Textarea";
import { Container } from "@/components/layout/Container";
import { EmptyState } from "@/components/dashboard/EmptyState";
import { useToast } from "@/hooks/useToast";
import { adminService } from "@/services/admin";
import type { JobOfferAdmin, JobOfferStatus, JobOfferUpdatePayload } from "@/types/jobOffer";
import type { ScrapingSourceInfo } from "@/types/scraping";
import { genericErrorMessage } from "@/utils/errorMessage";
import styles from "./page.module.css";

const PAGE_SIZE = 20;
const SEARCH_DEBOUNCE_MS = 300;

const STATUS_OPTIONS: { value: JobOfferStatus; label: string }[] = [
  { value: "ACTIVE", label: "Active" },
  { value: "INACTIVE", label: "Désactivée" },
  { value: "EXPIRED", label: "Expirée" },
];

function statusLabel(status: JobOfferStatus): string {
  return STATUS_OPTIONS.find((option) => option.value === status)?.label ?? status;
}

function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Date(value).toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit", year: "numeric" });
}

const DESCRIPTION_PREVIEW_LENGTH = 20;

function truncateDescription(text: string | null): string {
  if (!text) return "—";
  const trimmed = text.trim();
  if (!trimmed) return "—";
  return trimmed.length > DESCRIPTION_PREVIEW_LENGTH
    ? `${trimmed.slice(0, DESCRIPTION_PREVIEW_LENGTH)}...`
    : trimmed;
}

interface EditFormState {
  title: string;
  company_name: string;
  category: string;
  location: string;
  contract_type: string;
  experience_level: string;
  education_level: string;
  description_html: string;
  status: JobOfferStatus;
}

function toFormState(offer: JobOfferAdmin): EditFormState {
  return {
    title: offer.title,
    company_name: offer.company_name ?? "",
    category: offer.category ?? "",
    location: offer.location ?? "",
    contract_type: offer.contract_type ?? "",
    experience_level: offer.experience_level ?? "",
    education_level: offer.education_level ?? "",
    description_html: offer.description_html ?? "",
    status: offer.status,
  };
}

export default function AdminJobsPage() {
  const { showToast } = useToast();

  const [sources, setSources] = useState<ScrapingSourceInfo[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<JobOfferStatus | "">("");
  const [page, setPage] = useState(1);

  const [items, setItems] = useState<JobOfferAdmin[] | null>(null);
  const [total, setTotal] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [editing, setEditing] = useState<JobOfferAdmin | null>(null);
  const [editForm, setEditForm] = useState<EditFormState | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  const [deleting, setDeleting] = useState<JobOfferAdmin | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    adminService.listScrapingSources().then(setSources).catch(() => undefined);
    adminService.listJobCategories().then(setCategories).catch(() => undefined);
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSearch(searchInput.trim());
      setPage(1);
    }, SEARCH_DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  function reload() {
    let cancelled = false;
    setItems(null);
    setLoadError(null);
    adminService
      .listJobOffers(page, PAGE_SIZE, {
        search: search || undefined,
        source: sourceFilter || undefined,
        category: categoryFilter || undefined,
        status: statusFilter || undefined,
      })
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
  }

  useEffect(() => {
    return reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, search, sourceFilter, categoryFilter, statusFilter]);

  const hasActiveFilters = Boolean(search || sourceFilter || categoryFilter || statusFilter);

  function resetFilters() {
    setSearchInput("");
    setSearch("");
    setSourceFilter("");
    setCategoryFilter("");
    setStatusFilter("");
    setPage(1);
  }

  function openEdit(offer: JobOfferAdmin) {
    setEditing(offer);
    setEditForm(toFormState(offer));
  }

  async function handleSaveEdit() {
    if (!editing || !editForm) return;
    setIsSaving(true);
    try {
      const payload: JobOfferUpdatePayload = {
        title: editForm.title,
        company_name: editForm.company_name || undefined,
        category: editForm.category || undefined,
        location: editForm.location || undefined,
        contract_type: editForm.contract_type || undefined,
        experience_level: editForm.experience_level || undefined,
        education_level: editForm.education_level || undefined,
        description_html: editForm.description_html || undefined,
        status: editForm.status,
      };
      await adminService.updateJobOffer(editing.id, payload);
      showToast("Offre mise à jour.", "success");
      setEditing(null);
      setEditForm(null);
      reload();
    } catch (error) {
      showToast(genericErrorMessage(error), "error");
    } finally {
      setIsSaving(false);
    }
  }

  async function handleToggleStatus(offer: JobOfferAdmin) {
    const nextStatus: JobOfferStatus = offer.status === "ACTIVE" ? "INACTIVE" : "ACTIVE";
    try {
      await adminService.updateJobOffer(offer.id, { status: nextStatus });
      showToast(nextStatus === "ACTIVE" ? "Offre activée." : "Offre désactivée.", "success");
      reload();
    } catch (error) {
      showToast(genericErrorMessage(error), "error");
    }
  }

  async function handleConfirmDelete() {
    if (!deleting) return;
    setIsDeleting(true);
    try {
      await adminService.deleteJobOffer(deleting.id);
      showToast("Offre supprimée.", "success");
      setDeleting(null);
      reload();
    } catch (error) {
      showToast(genericErrorMessage(error), "error");
    } finally {
      setIsDeleting(false);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <div>
          <h1 className={styles.title}>Offres d&rsquo;emploi</h1>
          <p className={styles.subtitle}>
            {total} offre{total > 1 ? "s" : ""} collectée{total > 1 ? "s" : ""} par le scraping.
          </p>
        </div>
        <div className={styles.filters}>
          <Input
            type="search"
            placeholder="Rechercher un titre, une entreprise…"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            className={styles.search}
            aria-label="Rechercher une offre"
          />
          <Select
            value={categoryFilter}
            onChange={(event) => {
              setCategoryFilter(event.target.value);
              setPage(1);
            }}
            aria-label="Filtrer par catégorie"
          >
            <option value="">Toutes les catégories</option>
            {categories.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </Select>
          <Select
            value={sourceFilter}
            onChange={(event) => {
              setSourceFilter(event.target.value);
              setPage(1);
            }}
            aria-label="Filtrer par source"
          >
            <option value="">Toutes les sources</option>
            {sources.map((source) => (
              <option key={source.slug} value={source.slug}>
                {source.label}
              </option>
            ))}
          </Select>
          <Select
            value={statusFilter}
            onChange={(event) => {
              setStatusFilter(event.target.value as JobOfferStatus | "");
              setPage(1);
            }}
            aria-label="Filtrer par statut"
          >
            <option value="">Tous les statuts</option>
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
          {hasActiveFilters ? (
            <Button type="button" variant="ghost" small onClick={resetFilters}>
              Réinitialiser les filtres
            </Button>
          ) : null}
        </div>
      </div>

      {loadError ? (
        <Alert variant="error">{loadError}</Alert>
      ) : items === null ? (
        <div className={styles.tableWrap}>
          <Skeleton height={260} />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="Aucune offre ne correspond à ces critères."
          description="Lancez un scraping depuis la page Web Scraping, ou ajustez les filtres."
        />
      ) : (
        <>
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>Titre</th>
                  <th>Entreprise</th>
                  <th>Catégorie</th>
                  <th>Localisation</th>
                  <th>Publiée le</th>
                  <th>Source</th>
                  <th>Statut</th>
                  <th>Description</th>
                  <th>Actions</th>
                  <th aria-label="Actions" />
                </tr>
              </thead>
              <tbody>
                {items.map((offer) => (
                  <tr key={offer.id}>
                    <td className={styles.titleCell}>{offer.title}</td>
                    <td>{offer.company_name ?? "—"}</td>
                    <td>{offer.category ?? "—"}</td>
                    <td>{offer.location ?? "—"}</td>
                    <td>{formatDate(offer.publication_date)}</td>
                    <td>{offer.source}</td>
                    <td>
                      <span
                        className={[
                          styles.statusBadge,
                          offer.status === "ACTIVE" ? styles.statusActive : styles.statusInactive,
                        ].join(" ")}
                      >
                        {statusLabel(offer.status)}
                      </span>
                    </td>
                    <td title={offer.description_text ?? undefined}>
                      {truncateDescription(offer.description_text)}
                    </td>
                    <td>
                      <a
                        href={offer.status === "ACTIVE" ? `/jobs/${offer.id}` : offer.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className={styles.viewLink}
                      >
                        Afficher l&rsquo;offre
                      </a>
                    </td>
                    <td>
                      <Menu
                        ariaLabel={`Actions pour ${offer.title}`}
                        trigger={<span aria-hidden="true">⋯</span>}
                        items={[
                          { label: "Modifier", onClick: () => openEdit(offer) },
                          {
                            label: offer.status === "ACTIVE" ? "Désactiver" : "Activer",
                            onClick: () => handleToggleStatus(offer),
                          },
                          { label: "Supprimer", onClick: () => setDeleting(offer), danger: true },
                        ]}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} totalPages={totalPages} onChange={setPage} />
        </>
      )}

      <Modal
        isOpen={editing !== null && editForm !== null}
        onClose={() => {
          setEditing(null);
          setEditForm(null);
        }}
        title="Modifier l'offre"
        size="lg"
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => {
                setEditing(null);
                setEditForm(null);
              }}
            >
              Annuler
            </Button>
            <Button onClick={handleSaveEdit} isLoading={isSaving}>
              Enregistrer
            </Button>
          </>
        }
      >
        {editForm ? (
          <div className={styles.editForm}>
            <FormField label="Titre" htmlFor="edit-title">
              <Input
                id="edit-title"
                value={editForm.title}
                onChange={(event) => setEditForm({ ...editForm, title: event.target.value })}
              />
            </FormField>
            <FormField label="Entreprise" htmlFor="edit-company">
              <Input
                id="edit-company"
                value={editForm.company_name}
                onChange={(event) => setEditForm({ ...editForm, company_name: event.target.value })}
              />
            </FormField>
            <div className={styles.editRow}>
              <FormField label="Catégorie" htmlFor="edit-category">
                <Input
                  id="edit-category"
                  value={editForm.category}
                  onChange={(event) => setEditForm({ ...editForm, category: event.target.value })}
                />
              </FormField>
              <FormField label="Localisation" htmlFor="edit-location">
                <Input
                  id="edit-location"
                  value={editForm.location}
                  onChange={(event) => setEditForm({ ...editForm, location: event.target.value })}
                />
              </FormField>
            </div>
            <div className={styles.editRow}>
              <FormField label="Type de contrat" htmlFor="edit-contract">
                <Input
                  id="edit-contract"
                  value={editForm.contract_type}
                  onChange={(event) => setEditForm({ ...editForm, contract_type: event.target.value })}
                />
              </FormField>
              <FormField label="Expérience" htmlFor="edit-experience">
                <Input
                  id="edit-experience"
                  value={editForm.experience_level}
                  onChange={(event) => setEditForm({ ...editForm, experience_level: event.target.value })}
                />
              </FormField>
              <FormField label="Formation" htmlFor="edit-education">
                <Input
                  id="edit-education"
                  value={editForm.education_level}
                  onChange={(event) => setEditForm({ ...editForm, education_level: event.target.value })}
                />
              </FormField>
            </div>
            <FormField label="Statut" htmlFor="edit-status">
              <Select
                id="edit-status"
                value={editForm.status}
                onChange={(event) => setEditForm({ ...editForm, status: event.target.value as JobOfferStatus })}
              >
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField label="Description (HTML)" htmlFor="edit-description" hint="Assainie automatiquement à l'enregistrement.">
              <Textarea
                id="edit-description"
                rows={8}
                value={editForm.description_html}
                onChange={(event) => setEditForm({ ...editForm, description_html: event.target.value })}
              />
            </FormField>
          </div>
        ) : null}
      </Modal>

      <Modal
        isOpen={deleting !== null}
        onClose={() => setDeleting(null)}
        title="Supprimer cette offre ?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setDeleting(null)}>
              Annuler
            </Button>
            <Button variant="primary" onClick={handleConfirmDelete} isLoading={isDeleting}>
              Supprimer
            </Button>
          </>
        }
      >
        <p>
          L&rsquo;offre « {deleting?.title} » sera définitivement supprimée. Cette action est irréversible.
        </p>
      </Modal>
    </Container>
  );
}
