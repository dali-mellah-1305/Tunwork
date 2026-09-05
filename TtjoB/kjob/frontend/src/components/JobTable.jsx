import React from 'react';

export const JobTable = ({ jobs, loading, onSelectJob }) => {
  const getSourceBadgeClass = (source) => {
    if (!source) return 'badge-other';
    const s = source.toLowerCase();
    if (s.includes('keejob')) return 'badge-keejob';
    if (s.includes('tunisie')) return 'badge-tunisie';
    return 'badge-other';
  };

  const getContractBadgeClass = (contract) => {
    if (!contract) return 'badge-other';
    const c = contract.toLowerCase();
    if (c.includes('cdi')) return 'badge-cdi';
    if (c.includes('cdd')) return 'badge-cdd';
    if (c.includes('stage') || c.includes('pfe') || c.includes('initiation')) return 'badge-stage';
    if (c.includes('freelance') || c.includes('indépendant')) return 'badge-freelance';
    return 'badge-other';
  };

  if (loading) {
    return (
      <div className="table-responsive card">
        <table className="data-table">
          <thead>
            <tr>
              <th>Titre</th>
              <th>Entreprise</th>
              <th>Lieu</th>
              <th>Date</th>
              <th>Contrat</th>
              <th>Source</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {[...Array(8)].map((_, index) => (
              <tr key={index} className="skeleton-row">
                <td><div className="skeleton skeleton-text"></div></td>
                <td><div className="skeleton skeleton-text" style={{ width: '80px' }}></div></td>
                <td><div className="skeleton skeleton-text" style={{ width: '60px' }}></div></td>
                <td><div className="skeleton skeleton-text" style={{ width: '70px' }}></div></td>
                <td><div className="skeleton skeleton-badge"></div></td>
                <td><div className="skeleton skeleton-badge"></div></td>
                <td><div className="skeleton skeleton-button"></div></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  if (!jobs || jobs.length === 0) {
    return (
      <div className="card empty-state">
        <span className="empty-icon">🔍</span>
        <h3>Aucune offre d'emploi trouvée</h3>
        <p>Essayez de modifier vos critères de recherche ou lancez un nouveau scraping.</p>
      </div>
    );
  }

  return (
    <div className="table-responsive card">
      <table className="data-table">
        <thead>
          <tr>
            <th>Titre</th>
            <th>Entreprise</th>
            <th>Lieu</th>
            <th>Date</th>
            <th>Contrat</th>
            <th>Source</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody>
          {jobs.map((job) => (
            <tr key={job.id} onClick={() => onSelectJob(job)} className="clickable-row">
              <td className="job-title-cell" title={job.title}>
                <span className="font-semibold">{job.title}</span>
              </td>
              <td>{job.company || 'N/A'}</td>
              <td>{job.location || 'N/A'}</td>
              <td>{job.date || 'N/A'}</td>
              <td>
                <span className={`badge ${getContractBadgeClass(job.contract_type)}`}>
                  {job.contract_type || 'N/A'}
                </span>
              </td>
              <td>
                <span className={`badge ${getSourceBadgeClass(job.source)}`}>
                  {job.source || 'N/A'}
                </span>
              </td>
              <td onClick={(e) => e.stopPropagation()}>
                <a
                  href={job.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-secondary btn-xs"
                >
                  Voir →
                </a>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
export default JobTable;
