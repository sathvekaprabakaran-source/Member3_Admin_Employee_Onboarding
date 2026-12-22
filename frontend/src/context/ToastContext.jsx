import React, { createContext, useCallback, useContext, useState } from 'react';

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const addToast = useCallback((message, variant = 'success') => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, variant }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const dismiss = (id) => setToasts((prev) => prev.filter((t) => t.id !== id));

  const bgClass = (variant) => {
    if (variant === 'danger' || variant === 'error') return 'text-bg-danger';
    if (variant === 'warning') return 'text-bg-warning';
    if (variant === 'info') return 'text-bg-primary';
    return 'text-bg-success';
  };

  return (
    <ToastContext.Provider value={{ addToast }}>
      {children}
      <div className="hr-toast-container">
        {toasts.map((t) => (
          <div key={t.id} className={`toast show align-items-center border-0 shadow ${bgClass(t.variant)}`} role="alert">
            <div className="d-flex">
              <div className="toast-body small fw-medium">{t.message}</div>
              <button
                type="button"
                className="btn-close btn-close-white me-2 m-auto"
                aria-label="Close"
                onClick={() => dismiss(t.id)}
              />
            </div>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
