import React, { useCallback, useEffect, useState } from 'react';
import { EmptyState, LoadingSpinner } from '../components/FeedbackStates';
import Modal from '../components/Modal';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import api, { getApiError } from '../services/api';

const TASK_STATUSES = ['Pending', 'In Progress', 'Completed', 'Blocked', 'Skipped'];

export default function OnboardingPage() {
  const { hasRole } = useAuth();
  const { addToast } = useToast();
  const canEdit = hasRole('super_admin', 'hr_admin');

  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/onboarding')
      .then((res) => setItems(res.data || []))
      .catch((err) => addToast(getApiError(err, 'Failed to load onboarding records'), 'danger'))
      .finally(() => setLoading(false));
  }, [addToast]);

  useEffect(() => {
    load();
  }, [load]);

  const openDetail = (id) => {
    setDetailLoading(true);
    api
      .get(`/onboarding/${id}`)
      .then((r) => setSelected(r.data))
      .catch((err) => addToast(getApiError(err), 'danger'))
      .finally(() => setDetailLoading(false));
  };

  const updateTaskStatus = async (taskId, newStatus) => {
    try {
      const res = await api.patch(`/onboarding/${selected.id}/tasks/${taskId}`, { status: newStatus });
      setSelected(res.data);
      addToast(`Task updated to ${newStatus} (${res.data.progress_percentage}% complete).`);
      load();
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  return (
    <div>
      <div className="mb-3">
        <h4 className="fw-bold mb-0">Intelligent Employee Onboarding</h4>
        <p className="text-muted small mb-0">Track the 11-step onboarding workflow, deadlines, overdue alerts, and HR milestones.</p>
      </div>

      {loading ? (
        <LoadingSpinner />
      ) : items.length === 0 ? (
        <EmptyState icon="bi-diagram-3" title="No onboarding workflows active" subtitle="Select a candidate or accept an offer to initiate onboarding." />
      ) : (
        <div className="row g-3">
          {items.map((ob) => (
            <div key={ob.id} className="col-12 col-md-6 col-xl-4">
              <div className="hr-card p-3 h-100 d-flex flex-column justify-content-between">
                <div>
                  <div className="d-flex justify-content-between align-items-start mb-2">
                    <div>
                      <div className="fw-bold">{ob.person_name || `Workflow #${ob.id}`}</div>
                      <div className="small text-muted">{ob.position_title} • {ob.department_name}</div>
                    </div>
                    <StatusBadge status={ob.status} />
                  </div>

                  <div className="small mb-1 text-muted">
                    Current Stage: <strong className="text-dark">{ob.current_stage}</strong>
                  </div>

                  <div className="d-flex align-items-center justify-content-between small mt-2 mb-1">
                    <span>Progress ({ob.completed_tasks}/{ob.total_tasks} tasks)</span>
                    <span className="fw-bold text-primary">{ob.progress_percentage}%</span>
                  </div>
                  <div className="progress" style={{ height: 8 }}>
                    <div
                      className={`progress-bar ${ob.progress_percentage === 100 ? 'bg-success' : 'bg-primary'}`}
                      style={{ width: `${ob.progress_percentage}%` }}
                    />
                  </div>

                  <div className="d-flex flex-wrap gap-2 mt-3 small">
                    <span className="badge bg-light text-dark border">Pending: {ob.pending_tasks}</span>
                    {ob.overdue_tasks > 0 && (
                      <span className="badge bg-danger">Overdue: {ob.overdue_tasks}</span>
                    )}
                    {ob.assigned_hr_name && (
                      <span className="badge bg-light text-muted border">HR: {ob.assigned_hr_name}</span>
                    )}
                  </div>
                </div>

                <div className="mt-3 pt-2 border-top d-flex justify-content-between align-items-center">
                  <span className="small text-muted">Target: {ob.target_completion_date || 'TBD'}</span>
                  <button className="btn btn-sm btn-outline-primary" onClick={() => openDetail(ob.id)}>
                    Open Tracker
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal
        show={Boolean(selected) || detailLoading}
        title={selected ? `Onboarding Tracker — ${selected.person_name} (${selected.progress_percentage}%)` : 'Loading...'}
        size="xl"
        onClose={() => setSelected(null)}
      >
        {detailLoading && !selected ? (
          <LoadingSpinner />
        ) : selected && (
          <div>
            <div className="mb-3">
              <div className="d-flex justify-content-between small mb-1">
                <span>Workflow Status: <StatusBadge status={selected.status} /></span>
                <strong>{selected.completed_tasks} of {selected.total_tasks} completed</strong>
              </div>
              <div className="progress" style={{ height: 10 }}>
                <div
                  className={`progress-bar ${selected.progress_percentage === 100 ? 'bg-success' : 'bg-primary'}`}
                  style={{ width: `${selected.progress_percentage}%` }}
                />
              </div>
            </div>

            <div className="table-responsive">
              <table className="table table-hover hr-table mb-0">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Milestone Task</th>
                    <th>Category</th>
                    <th>Due Date</th>
                    <th>Status</th>
                    {canEdit && <th>Update</th>}
                  </tr>
                </thead>
                <tbody>
                  {(selected.tasks || []).map((t) => (
                    <tr key={t.id}>
                      <td className="fw-semibold">{t.stage_order}</td>
                      <td>
                        <div className="fw-semibold">{t.title}</div>
                        <div className="small text-muted">{t.description}</div>
                      </td>
                      <td>{t.category}</td>
                      <td className="text-nowrap">
                        {t.due_date || '-'}
                        {t.is_overdue && <span className="badge bg-danger ms-1">Overdue</span>}
                      </td>
                      <td><StatusBadge status={t.status} /></td>
                      {canEdit && (
                        <td>
                          <select
                            className="form-select form-select-sm"
                            style={{ minWidth: 135 }}
                            value={t.status}
                            onChange={(e) => updateTaskStatus(t.id, e.target.value)}
                          >
                            {TASK_STATUSES.map((st) => <option key={st} value={st}>{st}</option>)}
                          </select>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
