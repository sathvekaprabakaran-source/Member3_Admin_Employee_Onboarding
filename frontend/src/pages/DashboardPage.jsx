import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { LoadingSpinner } from '../components/FeedbackStates';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import api, { getApiError } from '../services/api';

const PIE_COLORS = ['#2563eb', '#16a34a', '#f59e0b', '#dc2626', '#7c3aed', '#64748b'];

export default function DashboardPage() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [data, setData] = useState(null);
  const [departments, setDepartments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ department: '', date_from: '', date_to: '' });

  const loadDashboard = useCallback(() => {
    setLoading(true);
    const params = {};
    if (filters.department) params.department = filters.department;
    if (filters.date_from) params.date_from = filters.date_from;
    if (filters.date_to) params.date_to = filters.date_to;
    api
      .get('/dashboard/summary', { params })
      .then((res) => setData(res.data))
      .catch((err) => addToast(getApiError(err, 'Failed to load dashboard'), 'danger'))
      .finally(() => setLoading(false));
  }, [filters, addToast]);

  useEffect(() => {
    api.get('/departments').then((r) => setDepartments(r.data || [])).catch(() => {});
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (loading && !data) return <LoadingSpinner label="Loading live dashboard metrics..." />;

  const k = data?.kpis || {};
  const c = data?.charts || {};

  const kpiCards = [
    { label: 'Total Candidates', value: k.total_candidates ?? 0, icon: 'bi-person-lines-fill', bg: '#eff6ff', color: '#2563eb' },
    { label: 'Shortlisted', value: k.shortlisted_candidates ?? 0, icon: 'bi-star-fill', bg: '#eef2ff', color: '#4f46e5' },
    { label: 'Assessment Done', value: k.assessment_completed ?? 0, icon: 'bi-code-slash', bg: '#f0fdf4', color: '#16a34a' },
    { label: 'Selected Candidates', value: k.selected_candidates ?? 0, icon: 'bi-person-check-fill', bg: '#ecfdf5', color: '#059669' },
    { label: 'Total Employees', value: k.total_employees ?? 0, icon: 'bi-people-fill', bg: '#eff6ff', color: '#1d4ed8' },
    { label: 'Active Employees', value: k.active_employees ?? 0, icon: 'bi-patch-check-fill', bg: '#f0fdf4', color: '#15803d' },
    { label: 'Pending Onboarding', value: k.pending_onboarding ?? 0, icon: 'bi-hourglass-split', bg: '#fffbeb', color: '#d97706' },
    { label: 'Completed Onboarding', value: k.completed_onboarding ?? 0, icon: 'bi-check2-all', bg: '#ecfdf5', color: '#059669' },
    { label: 'Pending Doc Verify', value: k.pending_document_verification ?? 0, icon: 'bi-file-earmark-medical', bg: '#fef2f2', color: '#dc2626' },
    { label: 'Offers Generated', value: k.offers_generated ?? 0, icon: 'bi-file-earmark-text', bg: '#f5f3ff', color: '#7c3aed' },
    { label: 'Offers Accepted', value: k.offers_accepted ?? 0, icon: 'bi-hand-thumbs-up-fill', bg: '#f0fdf4', color: '#16a34a' },
    { label: 'Offers Rejected', value: k.offers_rejected ?? 0, icon: 'bi-hand-thumbs-down-fill', bg: '#fef2f2', color: '#dc2626' },
  ];

  return (
    <div>
      {/* Header & Quick Actions */}
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <div>
          <h4 className="fw-bold mb-0">Executive Admin Dashboard</h4>
          <p className="text-muted small mb-0">Live workforce, recruitment pipeline, offer, and onboarding telemetry.</p>
        </div>
        <div className="d-flex flex-wrap gap-2">
          <button className="btn btn-sm btn-primary" onClick={() => navigate('/offers')}>
            <i className="bi bi-file-earmark-plus me-1" /> New Offer Letter
          </button>
          <button className="btn btn-sm btn-outline-primary" onClick={() => navigate('/employees')}>
            <i className="bi bi-person-plus me-1" /> Add Employee
          </button>
          <button className="btn btn-sm btn-outline-secondary" onClick={() => navigate('/documents')}>
            <i className="bi bi-upload me-1" /> Review Docs
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="hr-card p-3 mb-4">
        <div className="row g-2 align-items-end">
          <div className="col-12 col-md-3">
            <label className="form-label small text-muted mb-1">Department</label>
            <select
              className="form-select form-select-sm"
              value={filters.department}
              onChange={(e) => setFilters((f) => ({ ...f, department: e.target.value }))}
            >
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.id} value={d.name}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>
          <div className="col-6 col-md-3">
            <label className="form-label small text-muted mb-1">From Date</label>
            <input
              type="date"
              className="form-control form-control-sm"
              value={filters.date_from}
              onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value }))}
            />
          </div>
          <div className="col-6 col-md-3">
            <label className="form-label small text-muted mb-1">To Date</label>
            <input
              type="date"
              className="form-control form-control-sm"
              value={filters.date_to}
              onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value }))}
            />
          </div>
          <div className="col-12 col-md-3 d-flex gap-2">
            <button
              className="btn btn-sm btn-outline-secondary w-100"
              onClick={() => setFilters({ department: '', date_from: '', date_to: '' })}
            >
              Reset Filters
            </button>
            <button className="btn btn-sm btn-dark" onClick={loadDashboard} title="Refresh">
              <i className="bi bi-arrow-clockwise" />
            </button>
          </div>
        </div>
      </div>

      {/* 12 KPI Cards */}
      <div className="row g-3 mb-4">
        {kpiCards.map((card) => (
          <div key={card.label} className="col-6 col-md-4 col-xl-2">
            <div className="hr-kpi-card d-flex align-items-start justify-content-between gap-2">
              <div>
                <div className="hr-kpi-label">{card.label}</div>
                <div className="hr-kpi-value">{card.value}</div>
              </div>
              <div className="hr-kpi-icon" style={{ background: card.bg, color: card.color }}>
                <i className={`bi ${card.icon}`} />
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Charts Row 1 */}
      <div className="row g-3 mb-4">
        <div className="col-12 col-xl-6">
          <div className="hr-card p-3 h-100">
            <h6 className="fw-semibold mb-3">Recruitment Pipeline</h6>
            <div style={{ width: '100%', height: 260 }}>
              <ResponsiveContainer>
                <BarChart data={c.recruitment_pipeline || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="stage" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#2563eb" radius={[5, 5, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        <div className="col-12 col-xl-6">
          <div className="hr-card p-3 h-100">
            <h6 className="fw-semibold mb-3">Monthly Hiring &amp; Employee Growth</h6>
            <div style={{ width: '100%', height: 260 }}>
              <ResponsiveContainer>
                <AreaChart data={c.monthly_hiring || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Area type="monotone" dataKey="total_employees" name="Total Employees" stroke="#2563eb" fill="#dbeafe" />
                  <Area type="monotone" dataKey="hires" name="Monthly Hires" stroke="#16a34a" fill="#dcfce7" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="row g-3 mb-4">
        <div className="col-12 col-lg-5">
          <div className="hr-card p-3 h-100">
            <h6 className="fw-semibold mb-3">Department-wise Employees</h6>
            <div style={{ width: '100%', height: 240 }}>
              <ResponsiveContainer>
                <BarChart data={c.department_distribution || []} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                  <YAxis dataKey="department" type="category" width={115} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="employees" fill="#0f766e" radius={[0, 5, 5, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        <div className="col-12 col-md-6 col-lg-3">
          <div className="hr-card p-3 h-100">
            <h6 className="fw-semibold mb-3">Onboarding Progress</h6>
            <div style={{ width: '100%', height: 240 }}>
              <ResponsiveContainer>
                <PieChart>
                  <Pie
                    data={c.onboarding_stats || []}
                    dataKey="count"
                    nameKey="status"
                    innerRadius={45}
                    outerRadius={75}
                    paddingAngle={3}
                  >
                    {(c.onboarding_stats || []).map((_, idx) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        <div className="col-12 col-md-6 col-lg-4">
          <div className="hr-card p-3 h-100">
            <h6 className="fw-semibold mb-3">Offer &amp; Document Status</h6>
            <div className="small fw-semibold text-muted mb-1">Offers</div>
            <div className="d-flex flex-wrap gap-2 mb-3">
              {(c.offer_stats || []).map((item) => (
                <div key={item.status} className="border rounded px-2 py-1 small bg-light">
                  {item.status}: <strong>{item.count}</strong>
                </div>
              ))}
              {(!c.offer_stats || c.offer_stats.length === 0) && <span className="text-muted small">No offers yet</span>}
            </div>
            <div className="small fw-semibold text-muted mb-1">Documents</div>
            <div className="d-flex flex-wrap gap-2">
              {(c.document_stats || []).map((item) => (
                <div key={item.status} className="border rounded px-2 py-1 small bg-light">
                  {item.status}: <strong>{item.count}</strong>
                </div>
              ))}
              {(!c.document_stats || c.document_stats.length === 0) && <span className="text-muted small">No documents uploaded yet</span>}
            </div>
          </div>
        </div>
      </div>

      {/* Pending Tasks & Recent Activities */}
      <div className="row g-3">
        <div className="col-12 col-xl-6">
          <div className="hr-card overflow-hidden">
            <div className="px-3 py-2 border-bottom d-flex justify-content-between align-items-center">
              <h6 className="fw-semibold mb-0">Pending Onboarding Tasks</h6>
              <button className="btn btn-sm btn-link text-decoration-none p-0" onClick={() => navigate('/onboarding')}>
                View All
              </button>
            </div>
            <div className="table-responsive">
              <table className="table table-hover mb-0 hr-table">
                <thead>
                  <tr>
                    <th>Task</th>
                    <th>Category</th>
                    <th>Due Date</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {(data?.pending_tasks || []).map((t) => (
                    <tr key={t.id}>
                      <td className="fw-medium">
                        {t.title}
                        {t.is_overdue && <span className="badge bg-danger ms-2">Overdue</span>}
                      </td>
                      <td>{t.category}</td>
                      <td>{t.due_date || '-'}</td>
                      <td><StatusBadge status={t.status} /></td>
                    </tr>
                  ))}
                  {(!data?.pending_tasks || data.pending_tasks.length === 0) && (
                    <tr><td colSpan={4} className="text-center text-muted py-3">No pending tasks</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div className="col-12 col-xl-6">
          <div className="hr-card overflow-hidden">
            <div className="px-3 py-2 border-bottom d-flex justify-content-between align-items-center">
              <h6 className="fw-semibold mb-0">Recent Administrative Activity</h6>
              <button className="btn btn-sm btn-link text-decoration-none p-0" onClick={() => navigate('/admin')}>
                Audit Log
              </button>
            </div>
            <div className="table-responsive">
              <table className="table table-hover mb-0 hr-table">
                <thead>
                  <tr>
                    <th>Action</th>
                    <th>Entity</th>
                    <th>User</th>
                  </tr>
                </thead>
                <tbody>
                  {(data?.recent_activities || []).map((a) => (
                    <tr key={a.id}>
                      <td className="fw-medium small">{a.action}</td>
                      <td className="small text-muted">{a.entity_type} #{a.entity_id}</td>
                      <td className="small">{a.user_email}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
