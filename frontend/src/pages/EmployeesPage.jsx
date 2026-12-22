import React, { useCallback, useEffect, useState } from 'react';
import { EmptyState, LoadingSpinner } from '../components/FeedbackStates';
import Modal from '../components/Modal';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import api, { getApiError } from '../services/api';

const EMP_STATUSES = ['Pre-Onboarding', 'Active', 'On Leave', 'Inactive', 'Terminated'];

export default function EmployeesPage() {
  const { hasRole } = useAuth();
  const { addToast } = useToast();
  const canEdit = hasRole('super_admin', 'hr_admin');

  const [items, setItems] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [showAdd, setShowAdd] = useState(false);
  const [selected, setSelected] = useState(null);

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    department_id: '',
    designation_title: '',
    reporting_manager_name: '',
    joining_date: new Date().toISOString().slice(0, 10),
    employment_status: 'Pre-Onboarding',
    salary_annual: '',
  });

  const load = useCallback(() => {
    setLoading(true);
    const params = { page_size: 50 };
    if (search) params.search = search;
    if (statusFilter) params.employment_status = statusFilter;
    api
      .get('/employees', { params })
      .then((res) => setItems(res.data.items || []))
      .catch((err) => addToast(getApiError(err, 'Failed to load employees'), 'danger'))
      .finally(() => setLoading(false));
  }, [search, statusFilter, addToast]);

  useEffect(() => {
    api.get('/departments').then((r) => setDepartments(r.data || [])).catch(() => {});
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleAdd = async (e) => {
    e.preventDefault();
    try {
      await api.post('/employees', {
        ...form,
        department_id: form.department_id ? Number(form.department_id) : null,
        salary_annual: form.salary_annual ? Number(form.salary_annual) : null,
      });
      addToast('Employee record created.');
      setShowAdd(false);
      setForm({
        full_name: '', email: '', phone: '', department_id: '', designation_title: '',
        reporting_manager_name: '', joining_date: new Date().toISOString().slice(0, 10),
        employment_status: 'Pre-Onboarding', salary_annual: '',
      });
      load();
    } catch (err) {
      addToast(getApiError(err, 'Failed to create employee'), 'danger');
    }
  };

  const openProfile = async (id) => {
    try {
      const r = await api.get(`/employees/${id}`);
      setSelected(r.data);
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  const updateEmpStatus = async (empId, status) => {
    try {
      await api.patch(`/employees/${empId}`, { employment_status: status });
      addToast(`Employee status updated to ${status}.`);
      load();
      if (selected && selected.id === empId) openProfile(empId);
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  return (
    <div>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <div>
          <h4 className="fw-bold mb-0">Employee Directory</h4>
          <p className="text-muted small mb-0">Manage employee profiles, assignments, reporting managers, and employment status.</p>
        </div>
        {canEdit && (
          <button className="btn btn-sm btn-primary" onClick={() => setShowAdd(true)}>
            <i className="bi bi-person-plus me-1" /> Add Employee
          </button>
        )}
      </div>

      <div className="hr-card p-3 mb-3">
        <div className="row g-2">
          <div className="col-12 col-md-5">
            <input
              type="text"
              className="form-control form-control-sm"
              placeholder="Search name, email, employee ID, designation..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="col-6 col-md-4">
            <select className="form-select form-select-sm" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              {EMP_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div className="col-6 col-md-3">
            <button className="btn btn-sm btn-outline-secondary w-100" onClick={() => { setSearch(''); setStatusFilter(''); }}>
              Clear
            </button>
          </div>
        </div>
      </div>

      <div className="hr-card overflow-hidden">
        {loading ? (
          <LoadingSpinner />
        ) : items.length === 0 ? (
          <EmptyState icon="bi-people" title="No employees found" />
        ) : (
          <div className="table-responsive">
            <table className="table table-hover mb-0 hr-table">
              <thead>
                <tr>
                  <th>Employee ID</th>
                  <th>Name</th>
                  <th>Designation / Dept</th>
                  <th>Manager</th>
                  <th>Joining Date</th>
                  <th>Status</th>
                  <th className="text-end">Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((e) => (
                  <tr key={e.id}>
                    <td className="font-monospace small fw-semibold">{e.employee_code}</td>
                    <td>
                      <div className="fw-semibold">{e.full_name}</div>
                      <div className="small text-muted">{e.email}</div>
                    </td>
                    <td>
                      <div>{e.designation_title || '-'}</div>
                      <div className="small text-muted">{e.department_name || 'Unassigned'}</div>
                    </td>
                    <td>{e.reporting_manager_name || '-'}</td>
                    <td>{e.joining_date || '-'}</td>
                    <td><StatusBadge status={e.employment_status} /></td>
                    <td className="text-end">
                      <button className="btn btn-sm btn-outline-primary" onClick={() => openProfile(e.id)}>
                        Profile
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
        show={showAdd}
        title="Add Employee Record"
        size="lg"
        onClose={() => setShowAdd(false)}
        footer={
          <>
            <button className="btn btn-sm btn-outline-secondary" onClick={() => setShowAdd(false)}>Cancel</button>
            <button className="btn btn-sm btn-primary" onClick={handleAdd}>Create Employee</button>
          </>
        }
      >
        <form onSubmit={handleAdd}>
          <div className="row g-3">
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Full Name</label>
              <input className="form-control form-control-sm" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required />
            </div>
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Email</label>
              <input type="email" className="form-control form-control-sm" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
            </div>
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Phone</label>
              <input className="form-control form-control-sm" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </div>
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Department</label>
              <select className="form-select form-select-sm" value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })}>
                <option value="">-- Select Department --</option>
                {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Designation</label>
              <input className="form-control form-control-sm" value={form.designation_title} onChange={(e) => setForm({ ...form, designation_title: e.target.value })} />
            </div>
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Reporting Manager</label>
              <input className="form-control form-control-sm" value={form.reporting_manager_name} onChange={(e) => setForm({ ...form, reporting_manager_name: e.target.value })} />
            </div>
            <div className="col-md-4">
              <label className="form-label small fw-semibold">Joining Date</label>
              <input type="date" className="form-control form-control-sm" value={form.joining_date} onChange={(e) => setForm({ ...form, joining_date: e.target.value })} />
            </div>
            <div className="col-md-4">
              <label className="form-label small fw-semibold">Status</label>
              <select className="form-select form-select-sm" value={form.employment_status} onChange={(e) => setForm({ ...form, employment_status: e.target.value })}>
                {EMP_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
            <div className="col-md-4">
              <label className="form-label small fw-semibold">Annual Salary (USD)</label>
              <input type="number" className="form-control form-control-sm" value={form.salary_annual} onChange={(e) => setForm({ ...form, salary_annual: e.target.value })} />
            </div>
          </div>
        </form>
      </Modal>

      <Modal
        show={Boolean(selected)}
        title={selected ? `Employee Profile — ${selected.full_name} (${selected.employee_code})` : ''}
        size="lg"
        onClose={() => setSelected(null)}
      >
        {selected && (
          <div>
            <div className="row g-3 mb-3">
              <div className="col-md-6">
                <div className="p-3 border rounded bg-light small">
                  <div><strong>Email:</strong> {selected.email}</div>
                  <div className="mt-1"><strong>Phone:</strong> {selected.phone || '-'}</div>
                  <div className="mt-1"><strong>Department:</strong> {selected.department_name || 'Unassigned'}</div>
                  <div className="mt-1"><strong>Designation:</strong> {selected.designation_title || '-'}</div>
                  <div className="mt-1"><strong>Manager:</strong> {selected.reporting_manager_name || '-'}</div>
                </div>
              </div>
              <div className="col-md-6">
                <div className="p-3 border rounded bg-light small">
                  <div><strong>Documents:</strong> {selected.verified_document_count}/{selected.document_count} verified</div>
                  <div className="mt-1"><strong>Offers:</strong> {selected.offer_count}</div>
                  <div className="mt-1"><strong>Onboarding:</strong> {selected.onboarding_progress ?? 0}%</div>
                  <div className="mt-2">
                    <strong>Status:</strong>{' '}
                    {canEdit ? (
                      <select
                        className="form-select form-select-sm d-inline-block w-auto ms-1"
                        value={selected.employment_status}
                        onChange={(e) => updateEmpStatus(selected.id, e.target.value)}
                      >
                        {EMP_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                      </select>
                    ) : (
                      <StatusBadge status={selected.employment_status} />
                    )}
                  </div>
                </div>
              </div>
            </div>

            <div className="small fw-bold mb-1">Activity History</div>
            <ul className="list-group list-group-flush border rounded">
              {(selected.history || []).map((h) => (
                <li key={h.id} className="list-group-item small d-flex justify-content-between">
                  <div><strong>{h.action}</strong> — {h.details}</div>
                  <span className="text-muted">{new Date(h.created_at).toLocaleDateString()}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </Modal>
    </div>
  );
}
