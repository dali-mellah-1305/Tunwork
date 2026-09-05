import React, { useState } from 'react';
import KPICards from '../components/KPICards';
import Filters from '../components/Filters';
import JobTable from '../components/JobTable';
import Pagination from '../components/Pagination';
import JobDetailPane from '../components/JobDetailPane';
import useJobs from '../hooks/useJobs';
import useMetadata from '../hooks/useMetadata';

export const ResultsPage = () => {
  const {
    jobs,
    total,
    totalPages,
    page,
    filters,
    loading,
    error,
    setFilters,
    setPage,
  } = useJobs(25); // 25 jobs per page is perfect for UI

  const { metadata, loading: metaLoading } = useMetadata();
  const [selectedJob, setSelectedJob] = useState(null);

  return (
    <div className="page-container">
      <div className="page-header" style={{ marginBottom: '24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '16px' }}>
        <div>
          <h1 className="page-title" style={{ fontSize: '28px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '6px' }}>Résultats de Recherche</h1>
          <p className="page-subtitle" style={{ color: 'var(--text-secondary)', fontSize: '15px' }}>
            Consultez, recherchez et filtrez l'ensemble des offres d'emploi indexées dans la base de données.
          </p>
        </div>
        <div className="page-actions">
          <span className="total-indicator" style={{ background: 'var(--accent-glow)', border: '1px solid var(--border-accent)', padding: '8px 16px', borderRadius: '8px', fontSize: '14px', fontWeight: 600 }}>
            💼 {total} offres filtrées
          </span>
        </div>
      </div>

      <KPICards jobs={jobs} />

      <Filters
        filters={filters}
        onChange={setFilters}
        metadata={metadata}
      />

      {error && (
        <div className="alert alert-danger card" style={{ background: 'var(--danger-bg)', border: '1px solid var(--danger-border)', color: 'var(--danger)', padding: '16px', borderRadius: '12px', marginBottom: '24px' }}>
          ⚠️ {error}
        </div>
      )}

      <JobTable
        jobs={jobs}
        loading={loading}
        onSelectJob={setSelectedJob}
      />

      <Pagination
        page={page}
        totalPages={totalPages}
        onPageChange={setPage}
      />

      <JobDetailPane
        job={selectedJob}
        onClose={() => setSelectedJob(null)}
      />
    </div>
  );
};
export default ResultsPage;
