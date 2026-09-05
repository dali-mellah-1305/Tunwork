import React from 'react';

export const Filters = ({ filters, onChange, metadata }) => {
  const handleInputChange = (e) => {
    const { name, value } = e.target;
    onChange({ [name]: value });
  };

  const clearFilters = () => {
    onChange({
      search: '',
      source: '',
      contract_type: '',
      location: '',
      industry: '',
    });
  };

  return (
    <div className="card filters-container" style={{ padding: '20px', marginBottom: '20px' }}>
      <div className="filters-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '16px', alignItems: 'end' }}>
        <div className="form-group" style={{ marginBottom: 0 }}>
          <label className="form-label" htmlFor="search">Recherche</label>
          <input
            id="search"
            name="search"
            type="text"
            className="form-control"
            placeholder="Titre, entreprise..."
            value={filters.search}
            onChange={handleInputChange}
          />
        </div>

        <div className="form-group" style={{ marginBottom: 0 }}>
          <label className="form-label" htmlFor="filter-source">Source</label>
          <select
            id="filter-source"
            name="source"
            className="form-control"
            value={filters.source}
            onChange={handleInputChange}
          >
            <option value="">Toutes les sources</option>
            {metadata.sources.map((src) => (
              <option key={src} value={src}>{src}</option>
            ))}
          </select>
        </div>

        <div className="form-group" style={{ marginBottom: 0 }}>
          <label className="form-label" htmlFor="filter-contract">Contrat</label>
          <select
            id="filter-contract"
            name="contract_type"
            className="form-control"
            value={filters.contract_type}
            onChange={handleInputChange}
          >
            <option value="">Tous les types</option>
            {metadata.contract_types.map((type) => (
              <option key={type} value={type}>{type}</option>
            ))}
          </select>
        </div>

        <div className="form-group" style={{ marginBottom: 0 }}>
          <label className="form-label" htmlFor="filter-location">Ville / Lieu</label>
          <select
            id="filter-location"
            name="location"
            className="form-control"
            value={filters.location}
            onChange={handleInputChange}
          >
            <option value="">Tous les lieux</option>
            {metadata.locations.map((loc) => (
              <option key={loc} value={loc}>{loc}</option>
            ))}
          </select>
        </div>

        <div className="form-group" style={{ marginBottom: 0 }}>
          <label className="form-label" htmlFor="filter-industry">Secteur</label>
          <select
            id="filter-industry"
            name="industry"
            className="form-control"
            value={filters.industry}
            onChange={handleInputChange}
          >
            <option value="">Tous les secteurs</option>
            {metadata.industries.map((ind) => (
              <option key={ind} value={ind}>{ind}</option>
            ))}
          </select>
        </div>

        <button
          type="button"
          className="btn btn-secondary"
          onClick={clearFilters}
          style={{ height: '42px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}
        >
          🗑️ Réinitialiser
        </button>
      </div>
    </div>
  );
};
export default Filters;
