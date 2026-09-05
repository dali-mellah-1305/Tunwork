"use client";

import { useEffect, useState } from "react";
import { Container } from "@/components/layout/Container";
import { Alert } from "@/components/ui/Alert";
import { Input } from "@/components/ui/Input";
import { Pagination } from "@/components/ui/Pagination";
import { Select } from "@/components/ui/Select";
import { Skeleton } from "@/components/ui/Skeleton";
import { EmptyState } from "@/components/dashboard/EmptyState";
import { JobCard } from "@/components/jobs/JobCard";
import { jobOffersService } from "@/services/jobOffers";
import type { JobOfferListItem } from "@/types/jobOffer";
import { genericErrorMessage } from "@/utils/errorMessage";
import styles from "./page.module.css";

const PAGE_SIZE = 12;
const SEARCH_DEBOUNCE_MS = 300;

function SkeletonCard() {
  return (
    <div className={styles.skeletonCard}>
      <Skeleton height={20} width="70%" />
      <Skeleton height={14} width="40%" />
      <Skeleton height={14} width="60%" />
    </div>
  );
}

export default function JobsPage() {
  const [categories, setCategories] = useState<string[]>([]);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [location, setLocation] = useState("");
  const [contractType, setContractType] = useState("");
  const [page, setPage] = useState(1);

  const [items, setItems] = useState<JobOfferListItem[] | null>(null);
  const [total, setTotal] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    jobOffersService.listCategories().then(setCategories).catch(() => undefined);
  }, []);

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
    jobOffersService
      .list(page, PAGE_SIZE, {
        search: search || undefined,
        category: category || undefined,
        location: location || undefined,
        contractType: contractType || undefined,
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
  }, [page, search, category, location, contractType]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const hasActiveFilters = Boolean(search || category || location || contractType);

  return (
    <Container className={styles.page}>
      <div className={styles.header}>
        <h1 className={styles.title}>Offres d&rsquo;emploi</h1>
        <p className={styles.subtitle}>Parcourez les offres disponibles en Tunisie.</p>
      </div>

      <div className={styles.filters}>
        <Input
          type="search"
          placeholder="Rechercher un poste, une entreprise…"
          value={searchInput}
          onChange={(event) => {
            setSearchInput(event.target.value);
          }}
          className={styles.search}
          aria-label="Rechercher une offre"
        />
        <Select
          value={category}
          onChange={(event) => {
            setCategory(event.target.value);
            setPage(1);
          }}
          aria-label="Filtrer par catégorie"
        >
          <option value="">Toutes les catégories</option>
          {categories.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </Select>
        <Input
          placeholder="Localisation"
          value={location}
          onChange={(event) => {
            setLocation(event.target.value);
            setPage(1);
          }}
          className={styles.locationInput}
          aria-label="Filtrer par localisation"
        />
        <Input
          placeholder="Type de contrat (CDI, CDD…)"
          value={contractType}
          onChange={(event) => {
            setContractType(event.target.value);
            setPage(1);
          }}
          className={styles.locationInput}
          aria-label="Filtrer par type de contrat"
        />
      </div>

      {loadError ? (
        <Alert variant="error">{loadError}</Alert>
      ) : items === null ? (
        <div className={styles.grid}>
          {[0, 1, 2, 3, 4, 5].map((index) => (
            <SkeletonCard key={index} />
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title={hasActiveFilters ? "Aucune offre ne correspond à ces critères." : "Aucune offre disponible pour le moment."}
          description={hasActiveFilters ? "Essayez d'élargir vos filtres." : "Revenez bientôt : de nouvelles offres sont collectées régulièrement."}
        />
      ) : (
        <>
          <div className={styles.grid}>
            {items.map((job) => (
              <JobCard key={job.id} job={job} />
            ))}
          </div>
          <Pagination page={page} totalPages={totalPages} onChange={setPage} />
        </>
      )}
    </Container>
  );
}
