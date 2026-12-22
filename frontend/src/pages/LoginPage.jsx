import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { getApiError } from '../services/api';

const DEMO_ACCOUNTS = [
  { label: 'Super Admin', email: 'admin@enterprise-hr.com', pass: 'Admin@2026!', badge: 'primary' },
  { label: 'HR Admin', email: 'hr@enterprise-hr.com', pass: 'HrAdmin@2026!', badge: 'success' },
  { label: 'Doc Officer', email: 'officer@enterprise-hr.com', pass: 'DocOfficer@2026!', badge: 'info' },
  { label: 'Dept Manager', email: 'manager@enterprise-hr.com', pass: 'Manager@2026!', badge: 'secondary' },
];

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('admin@enterprise-hr.com');
  const [password, setPassword] = useState('Admin@2026!');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(email, password);
      navigate('/');
    } catch (err) {
      setError(getApiError(err, 'Invalid credentials'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-vh-100 d-flex align-items-center justify-content-center p-3" style={{ background: '#0f172a' }}>
      <div className="row g-0 shadow-lg rounded-4 overflow-hidden bg-white" style={{ maxWidth: 920, width: '100%' }}>
        <div
          className="col-md-5 d-none d-md-flex flex-column justify-content-between p-4 text-white"
          style={{ background: '#1e293b' }}
        >
          <div>
            <div className="d-flex align-items-center gap-2 mb-4">
              <div className="hr-brand-icon">
                <i className="bi bi-briefcase-fill" />
              </div>
              <span className="fw-bold fs-5">HR Ops Enterprise</span>
            </div>
            <h4 className="fw-bold mb-3">Admin Dashboard &amp; Employee Onboarding</h4>
            <p className="text-light opacity-75 small">
              Member 3 module of the AI-powered Recruitment and Employee Management platform.
              Manage candidates, smart document verification, offer letters, and end-to-end onboarding workflows.
            </p>
          </div>
          <div className="small text-secondary border-top border-secondary border-opacity-25 pt-3">
            <div><i className="bi bi-check2-circle text-info me-2" />PostgreSQL &amp; FastAPI RBAC</div>
            <div className="mt-1"><i className="bi bi-check2-circle text-info me-2" />PyMuPDF &amp; SHA-256 Document Review</div>
            <div className="mt-1"><i className="bi bi-check2-circle text-info me-2" />Member 1 &amp; 2 Integration Ready</div>
          </div>
        </div>

        <div className="col-md-7 p-4 p-lg-5">
          <h4 className="fw-bold mb-1">Sign in to Console</h4>
          <p className="text-muted small mb-4">Enter your authorized administrator or staff credentials.</p>

          {error && (
            <div className="alert alert-danger py-2 small">
              <i className="bi bi-exclamation-triangle me-2" />
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit}>
            <div className="mb-3">
              <label className="form-label small fw-semibold">Email Address</label>
              <input
                type="email"
                className="form-control"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div className="mb-3">
              <label className="form-label small fw-semibold">Password</label>
              <input
                type="password"
                className="form-control"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <button type="submit" className="btn btn-primary w-100 fw-semibold py-2" disabled={submitting}>
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-4 pt-3 border-top">
            <div className="text-muted small fw-semibold mb-2">Development Quick-Fill Roles</div>
            <div className="d-flex flex-wrap gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.label}
                  type="button"
                  className={`btn btn-sm btn-outline-${acc.badge}`}
                  onClick={() => {
                    setEmail(acc.email);
                    setPassword(acc.pass);
                  }}
                >
                  {acc.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
