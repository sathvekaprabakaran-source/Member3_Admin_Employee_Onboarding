import React, { useCallback, useEffect, useState } from 'react';
import { LoadingSpinner } from '../components/FeedbackStates';
import Modal from '../components/Modal';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import api, { getApiError } from '../services/api';

export default function DepartmentsPage() {
  const { hasRole } = useAuth();
  const { addToast } = useToast();
  const canEdit = hasRole('super_admin', 'hr_admin');

  const [tab, setTab] = useState('departments');
  const [departments, setDepartments] = useState([]);
  const [designations, setDesignations] = useState([]);
  const [loading, setLoading] = useState(true);

  const [showDeptModal, setShowDeptModal] = useState(false);
  const [deptForm, setDeptForm] = useState({ code: '', name: '', manager_name: '', description: '' });

  const [showDesigModal, setShowDesigModal] = useState(false);
  const [desigForm, setDesigForm] = useState({ title: '', level: 'L3', department_id: '', description: '' });

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([api.get('/departments'), api.get('/designations')])
      .then(([d1, d2]) => {
        setDepartments(d1.data || []);
        setDesignations(d2.data || []);
      })
      .catch((err) => addToast(getApiError(err), 'danger'))
      .finally(() => setLoading(false));
  }, [addToast]);

  useEffect(() => {
    load();
  }, [load]);

  const createDept = async (e) => {
    e.preventDefault();
    try {
      await api.post('/departments', deptForm);
      addToast('Department created.');
      setShowDeptModal(false);
      setDeptForm({ code: '', name: '', manager_name: '', description: '' });
      load();
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  const toggleDept = async (d) => {
    try {
      await api.patch(`/departments/${d.id}`, { is_active: !d.is_active });
      addToast(`Department ${d.is_active ? 'deactivated' : 'activated'}.`);
      load();
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  const createDesig = async (e) => {
    e.preventDefault();
    try {
      await api.post('/designations', { ...desigForm, department_id: Number(desigForm.department_id) });
      addToast('Designation created.');
      setShowDesigModal(false);
      setDesigForm({ title: '', level: 'L3', department_id: '', description: '' });
      load();
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  return (
    <div>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <div>
          <h4 className="fw-bold mb-0">Departments &amp; Designations</h4>
          <p className="text-muted small mb-0">Manage organizational structure, reporting managers, and role levels.</p>
        </div>
        {canEdit && (
          <div className="d-flex gap-2">
            <button className="btn btn-sm btn-primary" onClick={() => setShowDeptModal(true)}>+ Add Department</button>
            <button className="btn btn-sm btn-outline-primary" onClick={() => setShowDesigModal(true)}>+ Add Designation</button>
          </div>
        )}
      </div>

      <ul className="nav nav-tabs mb-3">
        <li className="nav-item">
          <button className={`nav-link ${tab === 'departments' ? 'active fw-semibold' : ''}`} onClick={() => setTab('departments')}>
            Departments ({departments.length})
          </button>
        </li>
        <li className="nav-item">
          <button className={`nav-link ${tab === 'designations' ? 'active fw-semibold' : ''}`} onClick={() => setTab('designations')}>
            Designations ({designations.length})
          </button>
        </li>
      </ul>

      <div className="hr-card overflow-hidden">
        {loading ? (
          <LoadingSpinner />
        ) : tab === 'departments' ? (
          <div className="table-responsive">
            <table className="table table-hover mb-0 hr-table">
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Department</th>
                  <th>Manager</th>
                  <th>Employees</th>
                  <th>Status</th>
                  {canEdit && <th className="text-end">Action</th>}
                </tr>
              </thead>
              <tbody>
                {departments.map((d) => (
                  <tr key={d.id}>
                    <td className="font-monospace fw-semibold">{d.code}</td>
                    <td>
                      <div className="fw-semibold">{d.name}</div>
                      <div className="small text-muted">{d.description}</div>
                    </td>
                    <td>{d.manager_name || '-'}</td>
                    <td><span className="badge bg-light text-dark border">{d.employee_count}</span></td>
                    <td><StatusBadge status={d.is_active ? 'Active' : 'Inactive'} /></td>
                    {canEdit && (
                      <td className="text-end">
                        <button className="btn btn-sm btn-outline-secondary" onClick={() => toggleDept(d)}>
                          {d.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="table table-hover mb-0 hr-table">
              <thead>
                <tr>
                  <th>Title</th>
                  <th>Level</th>
                  <th>Department</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {designations.map((ds) => (
                  <tr key={ds.id}>
                    <td className="fw-semibold">{ds.title}</td>
                    <td><span className="badge bg-light text-dark border">{ds.level || '-'}</span></td>
                    <td>{ds.department_name}</td>
                    <td><StatusBadge status={ds.is_active ? 'Active' : 'Inactive'} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        show={showDeptModal}
        title="Add Department"
        size="md"
        onClose={() => setShowDeptModal(false)}
        footer={
          <>
            <button className="btn btn-sm btn-outline-secondary" onClick={() => setShowDeptModal(false)}>Cancel</button>
            <button className="btn btn-sm btn-primary" onClick={createDept}>Create</button>
          </>
        }
      >
        <div className="row g-2">
          <div className="col-4">
            <label className="form-label small fw-semibold">Code</label>
            <input className="form-control form-control-sm" placeholder="ENG" value={deptForm.code} onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value })} />
          </div>
          <div className="col-8">
            <label className="form-label small fw-semibold">Name</label>
            <input className="form-control form-control-sm" value={deptForm.name} onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })} />
          </div>
          <div className="col-12">
            <label className="form-label small fw-semibold">Manager Name</label>
            <input className="form-control form-control-sm" value={deptForm.manager_name} onChange={(e) => setDeptForm({ ...deptForm, manager_name: e.target.value })} />
          </div>
          <div className="col-12">
            <label className="form-label small fw-semibold">Description</label>
            <textarea rows={2} className="form-control form-control-sm" value={deptForm.description} onChange={(e) => setDeptForm({ ...deptForm, description: e.target.value })} />
          </div>
        </div>
      </Modal>

      <Modal
        show={showDesigModal}
        title="Add Designation"
        size="md"
        onClose={() => setShowDesigModal(false)}
        footer={
          <>
            <button className="btn btn-sm btn-outline-secondary" onClick={() => setShowDesigModal(false)}>Cancel</button>
            <button className="btn btn-sm btn-primary" onClick={createDesig}>Create</button>
          </>
        }
      >
        <div className="row g-2">
          <div className="col-8">
            <label className="form-label small fw-semibold">Title</label>
            <input className="form-control form-control-sm" value={desigForm.title} onChange={(e) => setDesigForm({ ...desigForm, title: e.target.value })} />
          </div>
          <div className="col-4">
            <label className="form-label small fw-semibold">Level</label>
            <input className="form-control form-control-sm" value={desigForm.level} onChange={(e) => setDesigForm({ ...desigForm, level: e.target.value })} />
          </div>
          <div className="col-12">
            <label className="form-label small fw-semibold">Department</label>
            <select className="form-select form-select-sm" value={desigForm.department_id} onChange={(e) => setDesigForm({ ...desigForm, department_id: e.target.value })}>
              <option value="">-- Select Department --</option>
              {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
        </div>
      </Modal>
    </div>
  );
}
