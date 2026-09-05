import React, { useEffect, useState } from 'react';
import KPICards from '../components/KPICards';
import { SourceChart, ContractChart, LocationChart, IndustryChart } from '../components/AnalyticsCharts';
import { getJobs } from '../api/jobsApi';

export const AnalyticsPage = () => {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchAllData = async () => {
      try {
        setLoading(true);
        // Load up to 5000 jobs for statistical significance
        const data = await getJobs({ page: 1, per_page: 5000 });
        setJobs(data.jobs || []);
      } catch (err) {
        setError(err.message || 'Erreur lors du chargement des statistiques.');
      } finally {
        setLoading(false);
      }
    };
    fetchAllData();
  }, []);

  return (
    <div className="page-container">
      <div className="page-header" style={{ marginBottom: '24px' }}>
        <h1 className="page-title" style={{ fontSize: '28px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '6px' }}>Analytiques des Offres</h1>
        <p className="page-subtitle" style={{ color: 'var(--text-secondary)', fontSize: '15px' }}>
          Statistiques, visualisations et tendances du marché de l'emploi en Tunisie.
        </p>
      </div>

      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '200px', flexDirection: 'column', gap: '16px' }}>
          <div className="spinner" style={{ width: '40px', height: '40px', border: '3px solid rgba(255,255,255,0.05)', borderTopColor: 'var(--accent-primary)', borderRadius: '50%', animation: 'spin 1s linear infinite' }}></div>
          <span style={{ color: 'var(--text-secondary)' }}>Calcul des statistiques en cours...</span>
        </div>
      ) : error ? (
        <div className="alert alert-danger card" style={{ background: 'var(--danger-bg)', border: '1px solid var(--danger-border)', color: 'var(--danger)', padding: '16px', borderRadius: '12px' }}>
          ⚠️ {error}
        </div>
      ) : (
        <>
          <KPICards jobs={jobs} />

          <div className="analytics-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(450px, 1fr))', gap: '24px', marginTop: '24px' }}>
            <SourceChart jobs={jobs} />
            <ContractChart jobs={jobs} />
            <LocationChart jobs={jobs} />
            <IndustryChart jobs={jobs} />
          </div>
        </>
      )}
    </div>
  );
};
export default AnalyticsPage;
