import React, { useCallback, useEffect, useState } from 'react';
import { EmptyState, LoadingSpinner } from '../components/FeedbackStates';
import { useToast } from '../context/ToastContext';
import api, { getApiError } from '../services/api';

export default function NotificationsPage() {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/notifications')
      .then((res) => setItems(res.data || []))
      .catch((err) => addToast(getApiError(err), 'danger'))
      .finally(() => setLoading(false));
  }, [addToast]);

  useEffect(() => {
    load();
  }, [load]);

  const markRead = async (id) => {
    try {
      await api.patch(`/notifications/${id}/read`);
      load();
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  const markAllRead = async () => {
    try {
      await api.post('/notifications/mark-all-read');
      addToast('All notifications marked as read.');
      load();
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-3">
        <div>
          <h4 className="fw-bold mb-0">Notifications Center</h4>
          <p className="text-muted small mb-0">Real-time onboarding alerts, overdue task reminders, and document updates.</p>
        </div>
        <button className="btn btn-sm btn-outline-primary" onClick={markAllRead}>
          Mark All Read
        </button>
      </div>

      <div className="hr-card overflow-hidden">
        {loading ? (
          <LoadingSpinner />
        ) : items.length === 0 ? (
          <EmptyState icon="bi-bell-slash" title="All caught up" subtitle="No notifications at this time." />
        ) : (
          <div className="list-group list-group-flush">
            {items.map((n) => (
              <div
                key={n.id}
                className={`list-group-item d-flex justify-content-between align-items-start gap-3 ${!n.is_read ? 'bg-primary-subtle bg-opacity-25' : ''}`}
              >
                <div>
                  <div className="d-flex align-items-center gap-2">
                    {!n.is_read && <span className="badge bg-primary rounded-pill">New</span>}
                    <strong className="small">{n.title}</strong>
                    <span className="badge bg-light text-muted border text-uppercase" style={{ fontSize: '0.65rem' }}>
                      {n.category}
                    </span>
                  </div>
                  <div className="small text-muted mt-1">{n.message}</div>
                  <div className="text-secondary mt-1" style={{ fontSize: '0.72rem' }}>
                    {new Date(n.created_at).toLocaleString()}
                  </div>
                </div>
                {!n.is_read && (
                  <button className="btn btn-sm btn-outline-secondary text-nowrap" onClick={() => markRead(n.id)}>
                    Mark Read
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
