import React, { useCallback, useEffect, useState } from 'react';
import { EmptyState, LoadingSpinner } from '../components/FeedbackStates';
import Modal from '../components/Modal';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import api, { getApiError } from '../services/api';

const ADMIN_STATUSES = [
  'Under Review',
  'Shortlisted',
  'Assessment Completed',
  'Selected',
  'On Hold',
  'Rejected',
  'Converted to Employee',
];

export default function CandidatesPage() {
  const { hasRole } = useAuth();
  const { addToast } = useToast();
  const canEdit = hasRole('super_admin', 'hr_admin');

  const [items, setItems] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [search, setSearch] = useState('');
  const [department, setDepartment] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const [selected, setSelected] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [adminStatus, setAdminStatus] = useState('');
  const [hrRemarks, setHrRemarks] = useState('');

  const fetchCandidates = useCallback(() => {
    setLoading(true);
    const params = { page_size: 50 };
    if (search) params.search = search;
    if (department) params.department = department;
    if (statusFilter) params.status = statusFilter;
    api
      .get('/candidates', { params })
      .then((res) => setItems(res.data.items || []))
      .catch((err) => addToast(getApiError(err, 'Failed to load candidates'), 'danger'))
      .finally(() => setLoading(false));
  }, [search, department, statusFilter, addToast]);

  useEffect(() => {
    api.get('/departments').then((r) => setDepartments(r.data || [])).catch(() => {});
  }, []);

  useEffect(() => {
    fetchCandidates();
  }, [fetchCandidates]);

  const openProfile = (cand) => {
    setDetailLoading(true);
    api
      .get(`/candidates/${cand.id}`)
      .then((r) => {
        setSelected(r.data);
        setAdminStatus(r.data.final_selection_status);
        setHrRemarks(r.data.hr_remarks || '');
      })
      .catch((err) => addToast(getApiError(err), 'danger'))
      .finally(() => setDetailLoading(false));
  };

  const handleSync = async () => {
    setSyncing(true);
    try {
      const res = await api.post('/integrations/sync');
      addToast(
        `Sync complete (${res.data.mode} mode): ${res.data.member1_new_candidates} new from M1, ${res.data.member2_updated_assessments} updated from M2.`
      );
      fetchCandidates();
    } catch (err) {
      addToast(getApiError(err, 'Integration sync failed'), 'danger');
    } finally {
      setSyncing(false);
    }
  };

  const saveAdminStatus = async () => {
    try {
      await api.patch(`/candidates/${selected.id}/admin-status`, {
        final_selection_status: adminStatus,
        hr_remarks: hrRemarks,
      });
      addToast('Candidate administrative status updated.');
      setSelected(null);
      fetchCandidates();
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  return (
    <div>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <div>
          <h4 className="fw-bold mb-0">Candidate Management</h4>
          <p className="text-muted small mb-0">
            Displays read-only AI screening (Member 1) and code evaluation (Member 2) alongside Member 3 HR administration.
          </p>
        </div>
        {canEdit && (
          <button className="btn btn-sm btn-primary" onClick={handleSync} disabled={syncing}>
            <i className={`bi ${syncing ? 'bi-arrow-repeat' : 'bi-cloud-download'} me-1`} />
            {syncing ? 'Syncing...' : 'Sync M1 / M2 Data'}
          </button>
        )}
      </div>

      <div className="hr-card p-3 mb-3">
        <div className="row g-2">
          <div className="col-12 col-md-4">
            <input
              type="text"
              className="form-control form-control-sm"
              placeholder="Search name, email, candidate ID, position..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="col-6 col-md-3">
            <select className="form-select form-select-sm" value={department} onChange={(e) => setDepartment(e.target.value)}>
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.id} value={d.name}>{d.name}</option>
              ))}
            </select>
          </div>
          <div className="col-6 col-md-3">
            <select className="form-select form-select-sm" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Selection Statuses</option>
              {ADMIN_STATUSES.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
          <div className="col-12 col-md-2">
            <button
              className="btn btn-sm btn-outline-secondary w-100"
              onClick={() => { setSearch(''); setDepartment(''); setStatusFilter(''); }}
            >
              Clear
            </button>
          </div>
        </div>
      </div>

      <div className="hr-card overflow-hidden">
        {loading ? (
          <LoadingSpinner />
        ) : items.length === 0 ? (
          <EmptyState icon="bi-person-lines-fill" title="No candidates found" subtitle="Adjust filters or sync from Member 1/2." />
        ) : (
          <div className="table-responsive">
            <table className="table table-hover mb-0 hr-table">
              <thead>
                <tr>
                  <th>Candidate ID</th>
                  <th>Candidate</th>
                  <th>Position / Dept</th>
                  <th>M1 Screening <span className="hr-badge-source bg-info-subtle text-info-emphasis ms-1">M1</span></th>
                  <th>M2 Assessment <span className="hr-badge-source bg-primary-subtle text-primary-emphasis ms-1">M2</span></th>
                  <th>Admin Status <span className="hr-badge-source bg-dark-subtle text-dark-emphasis ms-1">M3</span></th>
                  <th className="text-end">Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((c) => (
                  <tr key={c.id}>
                    <td className="font-monospace small fw-semibold">{c.external_candidate_id}</td>
                    <td>
                      <div className="fw-semibold">{c.full_name}</div>
                      <div className="small text-muted">{c.email}</div>
                    </td>
                    <td>
                      <div>{c.applied_position}</div>
                      <div className="small text-muted">{c.department}</div>
                    </td>
                    <td>
                      {c.m1_screening_score != null ? (
                        <div>
                          <strong>{c.m1_screening_score}%</strong>{' '}
                          <StatusBadge status={c.m1_screening_result} />
                        </div>
                      ) : (
                        <span className="text-muted small">Pending</span>
                      )}
                    </td>
                    <td>
                      {c.m2_code_eval_score != null ? (
                        <div>
                          <strong>{c.m2_code_eval_score}%</strong>{' '}
                          <StatusBadge status={c.m2_assessment_result} />
                        </div>
                      ) : (
                        <StatusBadge status={c.m2_assessment_status || 'Not Started'} />
                      )}
                    </td>
                    <td><StatusBadge status={c.final_selection_status} /></td>
                    <td className="text-end">
                      <button className="btn btn-sm btn-outline-primary" onClick={() => openProfile(c)}>
                        View Profile
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        show={Boolean(selected) || detailLoading}
        title={selected ? `Candidate Profile — ${selected.full_name} (${selected.external_candidate_id})` : 'Loading...'}
        size="lg"
        onClose={() => setSelected(null)}
        footer={
          selected && canEdit ? (
            <>
              <button className="btn btn-sm btn-outline-secondary" onClick={() => setSelected(null)}>Close</button>
              <button className="btn btn-sm btn-primary" onClick={saveAdminStatus}>Save Admin Status</button>
            </>
          ) : null
        }
      >
        {detailLoading && !selected ? (
          <LoadingSpinner />
        ) : selected && (
          <div>
            <div className="row g-3 mb-3">
              <div className="col-md-6">
                <div className="border rounded p-3 bg-light h-100">
                  <div className="small fw-bold text-primary mb-2">MEMBER 1 — AI Resume Screening (Read-Only)</div>
                  <div className="small"><strong>Score:</strong> {selected.m1_screening_score ?? 'N/A'}%</div>
                  <div className="small mt-1"><strong>Result:</strong> <StatusBadge status={selected.m1_screening_result} /></div>
                  <div className="small mt-1"><strong>Resume:</strong> {selected.resume_filename || 'Not provided'}</div>
                  <div className="small mt-1 text-muted">{selected.resume_summary}</div>
                </div>
              </div>
              <div className="col-md-6">
                <div className="border rounded p-3 bg-light h-100">
                  <div className="small fw-bold text-info-emphasis mb-2">MEMBER 2 — Practical Assessment (Read-Only)</div>
                  <div className="small"><strong>Status:</strong> <StatusBadge status={selected.m2_assessment_status} /></div>
                  <div className="small mt-1"><strong>Code Eval Score:</strong> {selected.m2_code_eval_score ?? 'N/A'}%</div>
                  <div className="small mt-1"><strong>Result:</strong> <StatusBadge status={selected.m2_assessment_result} /></div>
                </div>
              </div>
            </div>

            <div className="border rounded p-3 mb-3">
              <div className="small fw-bold text-dark mb-2">MEMBER 3 — Administrative Status &amp; Remarks</div>
              <div className="row g-2">
                <div className="col-md-5">
                  <label className="form-label small">Selection Status</label>
                  <select
                    className="form-select form-select-sm"
                    value={adminStatus}
                    disabled={!canEdit}
                    onChange={(e) => setAdminStatus(e.target.value)}
                  >
                    {ADMIN_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                </div>
                <div className="col-md-7">
                  <label className="form-label small">HR Remarks</label>
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    value={hrRemarks}
                    disabled={!canEdit}
                    onChange={(e) => setHrRemarks(e.target.value)}
                  />
                </div>
              </div>
            </div>

            <div>
              <div className="small fw-bold mb-2">Candidate History Timeline</div>
              <ul className="list-group list-group-flush border rounded">
                {(selected.history || []).map((h) => (
                  <li key={h.id} className="list-group-item small d-flex justify-content-between gap-2">
                    <div>
                      <span className="badge bg-secondary-subtle text-dark me-2 text-uppercase">{h.source_module}</span>
                      <strong>{h.action}</strong>
                      {h.new_value && <span className="text-muted ms-2">→ {h.new_value}</span>}
                    </div>
                    <span className="text-muted text-nowrap">{new Date(h.created_at).toLocaleDateString()}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
