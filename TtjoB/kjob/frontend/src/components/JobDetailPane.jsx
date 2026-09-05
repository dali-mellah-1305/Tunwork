import React from 'react';

export const JobDetailPane = ({ job, onClose }) => {
  if (!job) return null;

  return (
    <>
      <div className="pane-overlay" onClick={onClose}></div>
      <div className="detail-pane open">
        <div className="pane-header">
          <div>
            <h2 className="pane-title">{job.title}</h2>
            <div className="pane-subtitle">{job.company || 'Entreprise non spécifiée'}</div>
          </div>
          <button className="pane-close-btn" onClick={onClose} aria-label="Fermer">✕</button>
        </div>

        <div className="pane-body">
          <div className="pane-meta-grid">
            <div className="meta-card">
              <span className="meta-label">📅 Date</span>
              <span className="meta-value">{job.date || 'Non spécifiée'}</span>
            </div>
            <div className="meta-card">
              <span className="meta-label">📍 Lieu</span>
              <span className="meta-value">{job.location || 'Non spécifié'}</span>
            </div>
            <div className="meta-card">
              <span className="meta-label">📄 Contrat</span>
              <span className="meta-value">{job.contract_type || 'Non spécifié'}</span>
            </div>
            <div className="meta-card">
              <span className="meta-label">💰 Salaire</span>
              <span className="meta-value">{job.salary || 'Non spécifié'}</span>
            </div>
            <div className="meta-card">
              <span className="meta-label">🎓 Éducation</span>
              <span className="meta-value">{job.education_level || 'Non spécifié'}</span>
            </div>
            <div className="meta-card">
              <span className="meta-label">💼 Expérience</span>
              <span className="meta-value">{job.experience || 'Non spécifiée'}</span>
            </div>
            {job.industry && (
              <div className="meta-card span-2">
                <span className="meta-label">🏢 Secteur</span>
                <span className="meta-value">{job.industry}</span>
              </div>
            )}
            {job.reference && (
              <div className="meta-card">
                <span className="meta-label">🆔 Réf</span>
                <span className="meta-value">{job.reference}</span>
              </div>
            )}
            {job.availability && (
              <div className="meta-card">
                <span className="meta-label">⏳ Dispo</span>
                <span className="meta-value">{job.availability}</span>
              </div>
            )}
          </div>

          <div className="pane-section">
            <h3 className="section-title">Description du poste</h3>
            <div className="description-content">
              {job.description_full ? (
                job.description_full.split('\n').map((para, i) => (
                  <p key={i}>{para}</p>
                ))
              ) : (
                <p className="text-muted">Aucune description détaillée fournie.</p>
              )}
            </div>
          </div>
        </div>

        <div className="pane-footer">
          <a
            href={job.url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-primary w-full text-center"
            style={{ display: 'block' }}
          >
            Postuler sur le site d'origine ↗
          </a>
        </div>
      </div>
    </>
  );
};
export default JobDetailPane;
