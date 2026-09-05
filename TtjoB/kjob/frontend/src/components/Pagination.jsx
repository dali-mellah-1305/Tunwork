import React from 'react';

export const Pagination = ({ page, totalPages, onPageChange }) => {
  if (totalPages <= 1) return null;

  return (
    <div className="pagination-container" style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '16px', marginTop: '24px' }}>
      <button
        type="button"
        className="btn btn-secondary"
        onClick={() => onPageChange(page - 1)}
        disabled={page <= 1}
        style={{ padding: '8px 16px', fontSize: '13px' }}
      >
        « Précédent
      </button>

      <span className="page-indicator" style={{ color: 'var(--text-secondary)', fontSize: '13px', fontFamily: 'var(--font-mono)' }}>
        Page <strong style={{ color: 'var(--text-primary)' }}>{page}</strong> sur <strong style={{ color: 'var(--text-primary)' }}>{totalPages}</strong>
      </span>

      <button
        type="button"
        className="btn btn-secondary"
        onClick={() => onPageChange(page + 1)}
        disabled={page >= totalPages}
        style={{ padding: '8px 16px', fontSize: '13px' }}
      >
        Suivant »
      </button>
    </div>
  );
};
export default Pagination;
