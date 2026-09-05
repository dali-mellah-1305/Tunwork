import { useState, useEffect, useCallback } from 'react';
import { getJobs } from '../api/jobsApi';

export const useJobs = (initialPerPage = 50) => {
  const [jobs, setJobs] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [perPage] = useState(initialPerPage);
  const [filters, setFiltersState] = useState({
    search: '',
    source: '',
    contract_type: '',
    location: '',
    industry: '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetchJobs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const activeFilters = {};
      Object.keys(filters).forEach((key) => {
        if (filters[key]) {
          activeFilters[key] = filters[key];
        }
      });
      const data = await getJobs({
        ...activeFilters,
        page,
        per_page: perPage,
      });
      setJobs(data.jobs);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err) {
      setError(err.message || 'Erreur lors du chargement des offres.');
    } finally {
      setLoading(false);
    }
  }, [filters, page, perPage]);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  const setFilters = (newFilters) => {
    setFiltersState((prev) => ({
      ...prev,
      ...newFilters,
    }));
    setPage(1); // reset to page 1 when filters change
  };

  const nextPage = () => {
    if (page < totalPages) {
      setPage((prev) => prev + 1);
    }
  };

  const prevPage = () => {
    if (page > 1) {
      setPage((prev) => prev - 1);
    }
  };

  return {
    jobs,
    total,
    totalPages,
    page,
    perPage,
    filters,
    loading,
    error,
    fetchJobs,
    setFilters,
    setPage,
    nextPage,
    prevPage,
  };
};
export default useJobs;
