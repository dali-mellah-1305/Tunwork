import React, { useState } from 'react';

export const ScraperForm = ({ isRunning, onStart, onStop }) => {
  const [source, setSource] = useState('Les deux');
  const [dateFilter, setDateFilter] = useState('');
  const [pages, setPages] = useState(3);
  const [mode, setMode] = useState('Complet (Détails)');
  const [delay, setDelay] = useState(0.5);

  const handleSubmit = (e) => {
    e.preventDefault();
    onStart({
      source,
      date_filter: dateFilter || null,
      pages: parseInt(pages),
      mode,
      delay: parseFloat(delay),
    });
  };

  return (
    <form className="card scraper-form" onSubmit={handleSubmit}>
      <h3 className="form-title">⚡ Configuration de Scraping</h3>
      
      <div className="form-group">
        <label className="form-label" htmlFor="source">Source d'emploi</label>
        <select
          id="source"
          className="form-control"
          value={source}
          onChange={(e) => setSource(e.target.value)}
          disabled={isRunning}
        >
          <option value="Les deux">Les deux sources</option>
          <option value="Keejob">Keejob uniquement</option>
          <option value="TunisieTravail">TunisieTravail uniquement</option>
        </select>
      </div>

      <div className="form-group">
        <label className="form-label" htmlFor="dateFilter">
          Date cible (JJ/MM/AAAA)
          <span className="label-tip" style={{ display: 'block', fontSize: '11px', color: 'var(--text-muted)', marginTop: '2px' }}>
            Laisse vide pour récupérer tout
          </span>
        </label>
        <input
          id="dateFilter"
          type="text"
          className="form-control"
          placeholder="Ex: 04/06/2026"
          value={dateFilter}
          onChange={(e) => setDateFilter(e.target.value)}
          disabled={isRunning}
        />
      </div>

      <div className="form-group">
        <div className="label-row" style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
          <label className="form-label" htmlFor="pages" style={{ marginBottom: 0 }}>Nombre de pages</label>
          <span className="value-badge" style={{ background: 'var(--accent-glow)', padding: '2px 8px', borderRadius: '4px', fontSize: '12px' }}>
            {pages} pages
          </span>
        </div>
        <input
          id="pages"
          type="range"
          min="1"
          max="50"
          className="range-control"
          value={pages}
          onChange={(e) => setPages(e.target.value)}
          disabled={isRunning}
          style={{ width: '100%' }}
        />
      </div>

      <div className="form-group">
        <label className="form-label">Mode d'exécution</label>
        <div className="radio-group" style={{ display: 'flex', gap: '10px' }}>
          <label className={`radio-label ${mode === 'Complet (Détails)' ? 'active' : ''}`} style={{ flex: 1, padding: '10px', border: '1px solid var(--border-color)', borderRadius: '8px', cursor: 'pointer', textAlign: 'center' }}>
            <input
              type="radio"
              name="mode"
              value="Complet (Détails)"
              checked={mode === 'Complet (Détails)'}
              onChange={() => setMode('Complet (Détails)')}
              disabled={isRunning}
              style={{ marginRight: '6px' }}
            />
            🔥 Détails
          </label>
          <label className={`radio-label ${mode === 'Rapide (Listing)' ? 'active' : ''}`} style={{ flex: 1, padding: '10px', border: '1px solid var(--border-color)', borderRadius: '8px', cursor: 'pointer', textAlign: 'center' }}>
            <input
              type="radio"
              name="mode"
              value="Rapide (Listing)"
              checked={mode === 'Rapide (Listing)'}
              onChange={() => setMode('Rapide (Listing)')}
              disabled={isRunning}
              style={{ marginRight: '6px' }}
            />
            ⚡ Listing
          </label>
        </div>
      </div>

      <div className="form-group">
        <div className="label-row" style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
          <label className="form-label" htmlFor="delay" style={{ marginBottom: 0 }}>Délai entre requêtes</label>
          <span className="value-badge" style={{ background: 'var(--accent-glow)', padding: '2px 8px', borderRadius: '4px', fontSize: '12px' }}>
            {delay} s
          </span>
        </div>
        <input
          id="delay"
          type="range"
          min="0.1"
          max="5.0"
          step="0.1"
          className="range-control"
          value={delay}
          onChange={(e) => setDelay(e.target.value)}
          disabled={isRunning}
          style={{ width: '100%' }}
        />
      </div>

      <div className="form-actions" style={{ marginTop: '20px' }}>
        {!isRunning ? (
          <button type="submit" className="btn btn-primary" style={{ width: '100%' }}>
            🚀 Lancer le scraping
          </button>
        ) : (
          <button
            type="button"
            className="btn btn-danger"
            onClick={onStop}
            style={{ width: '100%' }}
          >
            🛑 Arrêter le scraping
          </button>
        )}
      </div>
    </form>
  );
};
export default ScraperForm;
