import React from 'react';

export function LoadingSpinner({ label = 'Loading data...' }) {
  return (
    <div className="d-flex flex-column align-items-center justify-content-center py-5 text-muted">
      <div className="spinner-border spinner-border-sm text-primary mb-2" role="status" />
      <span className="small">{label}</span>
    </div>
  );
}

export function EmptyState({ icon = 'bi-inbox', title = 'No records found', subtitle = '' }) {
  return (
    <div className="text-center py-5 text-muted">
      <i className={`bi ${icon} fs-2 d-block mb-2 opacity-50`} />
      <div className="fw-semibold text-dark">{title}</div>
      {subtitle && <div className="small mt-1">{subtitle}</div>}
    </div>
  );
}
