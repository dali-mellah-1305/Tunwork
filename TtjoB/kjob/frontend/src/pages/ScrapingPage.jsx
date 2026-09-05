import React from 'react';
import ScraperForm from '../components/ScraperForm';
import TerminalLogs from '../components/TerminalLogs';
import useScraping from '../hooks/useScraping';

export const ScrapingPage = () => {
  const { isRunning, logs, status, error, startScraping, stopScraping } = useScraping();

  return (
    <div className="page-container">
      <div className="page-header" style={{ marginBottom: '24px' }}>
        <h1 className="page-title" style={{ fontSize: '28px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '6px' }}>Lancer le Scraping</h1>
        <p className="page-subtitle" style={{ color: 'var(--text-secondary)', fontSize: '15px' }}>
          Configurez et lancez l'extraction automatique d'offres d'emploi à partir de Keejob et TunisieTravail.
        </p>
      </div>

      {error && (
        <div className="alert alert-danger card" style={{ background: 'var(--danger-bg)', border: '1px solid var(--danger-border)', color: 'var(--danger)', padding: '16px', borderRadius: '12px', marginBottom: '24px' }}>
          ⚠️ <strong>Erreur :</strong> {error}
        </div>
      )}

      {status.status === 'completed' && (
        <div className="alert alert-success card" style={{ background: 'var(--success-bg)', border: '1px solid var(--success-border)', color: 'var(--success)', padding: '16px', borderRadius: '12px', marginBottom: '24px' }}>
          🎉 <strong>Scraping réussi !</strong> {status.inserted} nouvelles offres ajoutées, {status.dups} doublons ignorés. Les e-mails de notification ont été envoyés.
        </div>
      )}

      {status.status === 'stopped' && (
        <div className="alert alert-warning card" style={{ background: 'var(--warning-bg)', border: '1px solid var(--warning-border)', color: 'var(--warning)', padding: '16px', borderRadius: '12px', marginBottom: '24px' }}>
          🛑 <strong>Scraping interrompu.</strong> Les offres collectées jusqu'à présent ont été enregistrées ({status.inserted} nouvelles, {status.dups} doublons).
        </div>
      )}

      <div className="scraping-layout" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '24px', alignItems: 'start' }}>
        <div className="layout-left">
          <ScraperForm
            isRunning={isRunning}
            onStart={startScraping}
            onStop={stopScraping}
          />
        </div>
        <div className="layout-right">
          <TerminalLogs logs={logs} isRunning={isRunning} />
        </div>
      </div>
    </div>
  );
};
export default ScrapingPage;
