import React, { useCallback, useEffect, useState } from 'react';
import { LoadingSpinner } from '../components/FeedbackStates';
import Modal from '../components/Modal';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import api, { getApiError } from '../services/api';

export default function UsersAuditPage() {
  const { hasRole } = useAuth();
  const { addToast } = useToast();
  const isSuperAdmin = hasRole('super_admin');

  const [tab, setTab] = useState(isSuperAdmin ? 'users' : 'audit');
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ full_name: '', email: '', password: '', role_name: 'hr_admin' });

  const load = useCallback(() => {
    setLoading(true);
    const reqs = [api.get('/audit-logs?limit=100')];
    if (isSuperAdmin) {
      reqs.push(api.get('/users'));
      reqs.push(api.get('/users/roles'));
    }
    Promise.all(reqs)
      .then((res) => {
        setLogs(res[0].data || []);
        if (isSuperAdmin) {
          setUsers(res[1].data || []);
          setRoles(res[2].data || []);
        }
      })
      .catch((err) => addToast(getApiError(err), 'danger'))
      .finally(() => setLoading(false));
  }, [isSuperAdmin, addToast]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    try {
      await api.post('/users', form);
      addToast('User created successfully.');
      setShowCreate(false);
      setForm({ full_name: '', email: '', password: '', role_name: 'hr_admin' });
      load();
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-3">
        <div>
          <h4 className="fw-bold mb-0">Users, Roles &amp; Audit Logs</h4>
          <p className="text-muted small mb-0">Role-based access control and immutable administrative action history.</p>
        </div>
        {isSuperAdmin && (
          <button className="btn btn-sm btn-primary" onClick={() => setShowCreate(true)}>
            + Add User
          </button>
        )}
      </div>

      <ul className="nav nav-tabs mb-3">
        {isSuperAdmin && (
          <li className="nav-item">
            <button className={`nav-link ${tab === 'users' ? 'active fw-semibold' : ''}`} onClick={() => setTab('users')}>
              System Users ({users.length})
            </button>
          </li>
        )}
        <li className="nav-item">
          <button className={`nav-link ${tab === 'audit' ? 'active fw-semibold' : ''}`} onClick={() => setTab('audit')}>
            Audit Logs ({logs.length})
          </button>
        </li>
      </ul>

      <div className="hr-card overflow-hidden">
        {loading ? (
          <LoadingSpinner />
        ) : tab === 'users' && isSuperAdmin ? (
          <div className="table-responsive">
            <table className="table table-hover mb-0 hr-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Last Login</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="fw-semibold">{u.full_name}</td>
                    <td>{u.email}</td>
                    <td><span className="badge bg-primary-subtle text-primary-emphasis">{u.role?.display_name}</span></td>
                    <td><StatusBadge status={u.is_active ? 'Active' : 'Inactive'} /></td>
                    <td className="small text-muted">{u.last_login_at ? new Date(u.last_login_at).toLocaleString() : 'Never'}</td>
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
                  <th>Timestamp</th>
                  <th>Action</th>
                  <th>User</th>
                  <th>Role</th>
                  <th>Entity</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="small text-nowrap text-muted">{new Date(l.created_at).toLocaleString()}</td>
                    <td className="font-monospace small fw-semibold">{l.action}</td>
                    <td className="small">{l.user_email}</td>
                    <td className="small">{l.user_role}</td>
                    <td className="small text-muted">{l.entity_type} #{l.entity_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        show={showCreate}
        title="Create System User"
        size="md"
        onClose={() => setShowCreate(false)}
        footer={
          <>
            <button className="btn btn-sm btn-outline-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button className="btn btn-sm btn-primary" onClick={handleCreateUser}>Create User</button>
          </>
        }
      >
        <div className="row g-2">
          <div className="col-12">
            <label className="form-label small fw-semibold">Full Name</label>
            <input className="form-control form-control-sm" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </div>
          <div className="col-12">
            <label className="form-label small fw-semibold">Email</label>
            <input type="email" className="form-control form-control-sm" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div className="col-12">
            <label className="form-label small fw-semibold">Password (min 8 chars)</label>
            <input type="password" className="form-control form-control-sm" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </div>
          <div className="col-12">
            <label className="form-label small fw-semibold">Role</label>
            <select className="form-select form-select-sm" value={form.role_name} onChange={(e) => setForm({ ...form, role_name: e.target.value })}>
              {roles.map((r) => <option key={r.name} value={r.name}>{r.display_name}</option>)}
            </select>
          </div>
        </div>
      </Modal>
    </div>
  );
}
