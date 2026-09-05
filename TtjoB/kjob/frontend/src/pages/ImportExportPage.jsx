import React, { useState } from 'react';
import { downloadCSV, downloadJSON, downloadExcel } from '../api/exportsApi';
import { sendItJobsEmail, uploadFile } from '../api/emailApi';

export const ImportExportPage = () => {
  const [maxJobs, setMaxJobs] = useState(10);
  const [emailLoading, setEmailLoading] = useState(false);
  const [emailStatus, setEmailStatus] = useState(null);
  
  const [uploadLoading, setUploadLoading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState(null);
  const [dragActive, setDragActive] = useState(false);

  const handleSendEmail = async () => {
    setEmailLoading(true);
    setEmailStatus(null);
    try {
      const res = await sendItJobsEmail(maxJobs);
      setEmailStatus({ success: true, message: res.message || 'Email envoyé avec succès !' });
    } catch (err) {
      setEmailStatus({ success: false, message: err.message || "Erreur lors de l'envoi." });
    } finally {
      setEmailLoading(false);
    }
  };

  const handleFileUpload = async (file) => {
    if (!file) return;
    setUploadLoading(true);
    setUploadStatus(null);
    try {
      const res = await uploadFile(file);
      setUploadStatus({
        success: true,
        inserted: res.inserted,
        dups: res.dups,
        logs: res.logs || [],
      });
    } catch (err) {
      setUploadStatus({ success: false, message: err.message || "Erreur d'importation." });
    } finally {
      setUploadLoading(false);
    }
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileUpload(e.dataTransfer.files[0]);
    }
  };

  return (
    <div className="page-container">
      <div className="page-header" style={{ marginBottom: '24px' }}>
        <h1 className="page-title" style={{ fontSize: '28px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '6px' }}>Import, Export &amp; E-mails</h1>
        <p className="page-subtitle" style={{ color: 'var(--text-secondary)', fontSize: '15px' }}>
          Gérez l'ingestion de fichiers externes, exportez la base de données locale ou déclenchez des alertes e-mails manuelles.
        </p>
      </div>

      <div className="import-export-layout" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(350px, 1fr))', gap: '24px' }}>
        
        {/* Left Column: Import / Export */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          
          {/* File Importer */}
          <div className="card" style={{ padding: '24px' }}>
            <h3 style={{ fontSize: '18px', fontWeight: 600, marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>📥 Importer des Données</h3>
            
            <div
              className={`dropzone ${dragActive ? 'active' : ''}`}
              onDragEnter={handleDrag}
              onDragOver={handleDrag}
              onDragLeave={handleDrag}
              onDrop={handleDrop}
              style={{
                border: '2px dashed var(--border-color)',
                borderRadius: '12px',
                padding: '32px 16px',
                textAlign: 'center',
                cursor: 'pointer',
                background: dragActive ? 'rgba(79, 70, 229, 0.05)' : 'rgba(255,255,255,0.01)',
                borderColor: dragActive ? 'var(--accent-primary)' : 'var(--border-color)',
                transition: 'all 0.2s ease',
              }}
            >
              <input
                type="file"
                id="file-upload"
                accept=".csv,.json"
                style={{ display: 'none' }}
                onChange={(e) => handleFileUpload(e.target.files[0])}
              />
              <label htmlFor="file-upload" style={{ cursor: 'pointer' }}>
                <div style={{ fontSize: '32px', marginBottom: '8px' }}>📁</div>
                <span style={{ fontSize: '14px', color: 'var(--text-primary)', fontWeight: 500, display: 'block' }}>
                  Glissez-déposez un fichier .csv ou .json
                </span>
                <span style={{ fontSize: '12px', color: 'var(--text-muted)', display: 'block', marginTop: '4px' }}>
                  Ou cliquez pour parcourir
                </span>
              </label>
            </div>

            {uploadLoading && (
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginTop: '16px', color: 'var(--text-secondary)', fontSize: '13px' }}>
                <div className="spinner" style={{ width: '16px', height: '16px', border: '2px solid rgba(255,255,255,0.1)', borderTopColor: 'var(--accent-primary)', borderRadius: '50%', animation: 'spin 1s linear infinite' }}></div>
                Importation des données en cours...
              </div>
            )}

            {uploadStatus && uploadStatus.success && (
              <div style={{ marginTop: '16px', background: 'var(--success-bg)', border: '1px solid var(--success-border)', color: 'var(--success)', padding: '12px', borderRadius: '8px', fontSize: '13px' }}>
                <strong>Succès !</strong> {uploadStatus.inserted} offres insérées, {uploadStatus.dups} doublons ignorés.
                {uploadStatus.logs.length > 0 && (
                  <div style={{ maxHeight: '100px', overflowY: 'auto', marginTop: '8px', fontSize: '11px', fontFamily: 'var(--font-mono)', opacity: 0.8 }}>
                    {uploadStatus.logs.map((l, i) => <div key={i}>{l}</div>)}
                  </div>
                )}
              </div>
            )}

            {uploadStatus && !uploadStatus.success && (
              <div style={{ marginTop: '16px', background: 'var(--danger-bg)', border: '1px solid var(--danger-border)', color: 'var(--danger)', padding: '12px', borderRadius: '8px', fontSize: '13px' }}>
                <strong>Erreur :</strong> {uploadStatus.message}
              </div>
            )}
          </div>

          {/* Export Database */}
          <div className="card" style={{ padding: '24px' }}>
            <h3 style={{ fontSize: '18px', fontWeight: 600, marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>📤 Exporter la Base de Données</h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '13px', marginBottom: '20px' }}>
              Téléchargez l'intégralité des offres d'emploi sauvegardées sous le format de votre choix :
            </p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              <button onClick={downloadCSV} className="btn btn-secondary" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px', width: '100%' }}>
                <span>📊</span> Télécharger en CSV
              </button>
              <button onClick={downloadJSON} className="btn btn-secondary" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px', width: '100%' }}>
                <span>📄</span> Télécharger en JSON
              </button>
              <button onClick={downloadExcel} className="btn btn-secondary" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px', width: '100%' }}>
                <span>📈</span> Télécharger en Excel (.xlsx)
              </button>
            </div>
          </div>
        </div>

        {/* Right Column: Emails & SMTP Config */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          
          {/* Email Trigger Card */}
          <div className="card" style={{ padding: '24px' }}>
            <h3 style={{ fontSize: '18px', fontWeight: 600, marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>🚀 Alerte E-mail Manuelle</h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '13px', marginBottom: '20px' }}>
              Déclenchez manuellement un e-mail contenant les dernières offres IT détectées.
            </p>
            
            <div className="form-group" style={{ marginBottom: '20px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
                <label className="form-label" htmlFor="max-jobs" style={{ marginBottom: 0 }}>Nombre max d'offres à inclure</label>
                <span style={{ fontSize: '13px', color: 'var(--accent-secondary)', fontWeight: 600 }}>{maxJobs} offres</span>
              </div>
              <input
                id="max-jobs"
                type="range"
                min="1"
                max="50"
                value={maxJobs}
                onChange={(e) => setMaxJobs(parseInt(e.target.value))}
                style={{ width: '100%' }}
              />
            </div>

            <button
              onClick={handleSendEmail}
              disabled={emailLoading}
              className="btn btn-primary"
              style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px', width: '100%' }}
            >
              {emailLoading ? (
                <>
                  <div className="spinner" style={{ width: '16px', height: '16px', border: '2px solid rgba(255,255,255,0.1)', borderTopColor: 'white', borderRadius: '50%', animation: 'spin 1s linear infinite' }}></div>
                  Envoi en cours...
                </>
              ) : (
                <>
                  <span>✉️</span> Envoyer l'alerte e-mail IT
                </>
              )}
            </button>

            {emailStatus && (
              <div
                style={{
                  marginTop: '16px',
                  background: emailStatus.success ? 'var(--success-bg)' : 'var(--danger-bg)',
                  border: `1px solid ${emailStatus.success ? 'var(--success-border)' : 'var(--danger-border)'}`,
                  color: emailStatus.success ? 'var(--success)' : 'var(--danger)',
                  padding: '12px',
                  borderRadius: '8px',
                  fontSize: '13px'
                }}
              >
                {emailStatus.message}
              </div>
            )}
          </div>

          {/* SMTP Config Read-Only */}
          <div className="card" style={{ padding: '24px' }}>
            <h3 style={{ fontSize: '18px', fontWeight: 600, marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>⚙️ Paramètres SMTP</h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '13px', marginBottom: '16px' }}>
              Détails de configuration de messagerie définis dans le backend (.env) :
            </p>
            <div className="smtp-info-grid" style={{ display: 'grid', gap: '12px', fontSize: '12px', fontFamily: 'var(--font-mono)', background: 'rgba(255,255,255,0.02)', padding: '16px', borderRadius: '8px', border: '1px solid var(--border-color)' }}>
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Serveur SMTP :</span>
                <span style={{ color: 'var(--text-primary)', marginLeft: '8px' }}>smtp.gmail.com (SSL/TLS)</span>
              </div>
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Port :</span>
                <span style={{ color: 'var(--text-primary)', marginLeft: '8px' }}>587</span>
              </div>
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Expéditeur :</span>
                <span style={{ color: 'var(--text-primary)', marginLeft: '8px' }}>ayied.ayied2003@gmail.com</span>
              </div>
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Destinataires :</span>
                <div style={{ color: 'var(--text-primary)', marginTop: '4px', paddingLeft: '8px', borderLeft: '2px solid var(--accent-primary)' }}>
                  abdelkarim.mars@gmail.com<br />
                  aayed8815@gmail.com
                </div>
              </div>
            </div>
          </div>

        </div>

      </div>
    </div>
  );
};
export default ImportExportPage;
