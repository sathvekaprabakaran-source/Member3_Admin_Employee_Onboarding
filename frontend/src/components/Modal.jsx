import React from 'react';

export default function Modal({ show, title, size = 'lg', onClose, children, footer }) {
  if (!show) return null;
  const maxWidth =
    size === 'xl' ? '1040px' : size === 'lg' ? '780px' : size === 'sm' ? '440px' : '600px';

  return (
    <div className="hr-modal-backdrop" onClick={onClose}>
      <div
        className="hr-modal-panel"
        style={{ maxWidth }}
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
      >
        <div className="d-flex align-items-center justify-content-between px-4 py-3 border-bottom bg-light">
          <h6 className="mb-0 fw-semibold text-dark">{title}</h6>
          <button type="button" className="btn-close" aria-label="Close" onClick={onClose} />
        </div>
        <div className="hr-modal-body">{children}</div>
        {footer && <div className="px-4 py-3 border-top bg-light d-flex justify-content-end gap-2">{footer}</div>}
      </div>
    </div>
  );
}
