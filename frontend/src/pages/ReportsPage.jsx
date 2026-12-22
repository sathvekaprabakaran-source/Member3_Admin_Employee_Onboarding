import React, { useEffect, useState } from 'react';
import { LoadingSpinner } from '../components/FeedbackStates';
import { useToast } from '../context/ToastContext';
import api, { downloadAuthenticatedFile, getApiError } from '../services/api';

export default function ReportsPage() {
  const { addToast } = useToast();
  const [analytics, setAnalytics] = useState(null);
  const [departments, setDepartments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);

  const [reportType, setReportType] = useState('employees');
  const [department, setDepartment] = useState('');
  const [status, setStatus] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  useEffect(() => {
    Promise.all([api.get('/reports/analytics'), api.get('/departments')])
      .then(([a, d]) => {
        setAnalytics(a.data);
        setDepartments(d.data || []);
      })
      .catch((err) => addToast(getApiError(err), 'danger'))
      .finally(() => setLoading(false));
  }, [addToast]);

  const handleExport = async (fmt) => {
    setExporting(true);
    try {
      const qs = new URLSearchParams({ report_type: reportType, fmt });
      if (department) qs.set('department', department);
      if (status) qs.set('status', status);
      if (dateFrom) qs.set('date_from', dateFrom);
      if (dateTo) qs.set('date_to', dateTo);
      const ext = fmt === 'excel' ? 'xlsx' : fmt;
      await downloadAuthenticatedFile(`/reports/export?${qs.toString()}`, `member3_${reportType}_report.${ext}`);
      addToast(`Exported ${reportType} report as ${ext.toUpperCase()}.`);
    } catch (err) {
      addToast(getApiError(err, 'Export failed'), 'danger');
    } finally {
      setExporting(false);
    }
  };

  if (loading) return <LoadingSpinner />;

  const metrics = [
    { label: 'Total Employees', value: analytics?.total_employees ?? 0, icon: 'bi-people-fill', color: 'primary' },
    { label: 'Active Employees', value: analytics?.active_employees ?? 0, icon: 'bi-check-circle-fill', color: 'success' },
    { label: 'Onboarding Completion Rate', value: `${analytics?.onboarding_completion_rate ?? 0}%`, icon: 'bi-diagram-3-fill', color: 'info' },
    { label: 'Offer Acceptance Rate', value: `${analytics?.offer_acceptance_rate ?? 0}%`, icon: 'bi-hand-thumbs-up-fill', color: 'success' },
    { label: 'Candidate Selection Rate', value: `${analytics?.candidate_selection_rate ?? 0}%`, icon: 'bi-person-check-fill', color: 'primary' },
    { label: 'Pending Doc Verification', value: analytics?.pending_document_verification ?? 0, icon: 'bi-file-earmark-medical', color: 'warning' },
  ];

  return (
    <div>
      <div className="mb-3">
        <h4 className="fw-bold mb-0">Workforce Analytics &amp; Reports</h4>
        <p className="text-muted small mb-0">Database-driven HR analytics and exportable CSV, Excel, and PDF reports.</p>
      </div>

      <div className="row g-3 mb-4">
        {metrics.map((m) => (
          <div key={m.label} className="col-6 col-lg-4">
            <div className="hr-kpi-card d-flex justify-content-between align-items-center">
              <div>
                <div className="hr-kpi-label">{m.label}</div>
                <div className="hr-kpi-value">{m.value}</div>
              </div>
              <i className={`bi ${m.icon} fs-2 text-${m.color} opacity-75`} />
            </div>
          </div>
        ))}
      </div>

      <div className="hr-card p-4">
        <h6 className="fw-semibold mb-3">Export Custom Report</h6>
        <div className="row g-3 mb-3">
          <div className="col-md-3">
            <label className="form-label small fw-semibold">Report Type</label>
            <select className="form-select form-select-sm" value={reportType} onChange={(e) => setReportType(e.target.value)}>
              <option value="employees">Employees Directory</option>
              <option value="candidates">Candidate Pipeline</option>
              <option value="onboarding">Onboarding Progress</option>
              <option value="offers">Offer Letters</option>
            </select>
          </div>
          <div className="col-md-3">
            <label className="form-label small fw-semibold">Department</label>
            <select className="form-select form-select-sm" value={department} onChange={(e) => setDepartment(e.target.value)}>
              <option value="">All Departments</option>
              {departments.map((d) => <option key={d.id} value={d.name}>{d.name}</option>)}
            </select>
          </div>
          <div className="col-md-2">
            <label className="form-label small fw-semibold">Status Filter</label>
            <input className="form-control form-control-sm" placeholder="Optional" value={status} onChange={(e) => setStatus(e.target.value)} />
          </div>
          <div className="col-md-2">
            <label className="form-label small fw-semibold">From Date</label>
            <input type="date" className="form-control form-control-sm" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </div>
          <div className="col-md-2">
            <label className="form-label small fw-semibold">To Date</label>
            <input type="date" className="form-control form-control-sm" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </div>
        </div>

        <div className="d-flex flex-wrap gap-2">
          <button className="btn btn-sm btn-outline-success" disabled={exporting} onClick={() => handleExport('csv')}>
            <i className="bi bi-filetype-csv me-1" /> Export CSV
          </button>
          <button className="btn btn-sm btn-success" disabled={exporting} onClick={() => handleExport('excel')}>
            <i className="bi bi-file-earmark-excel me-1" /> Export Excel (.xlsx)
          </button>
          <button className="btn btn-sm btn-danger" disabled={exporting} onClick={() => handleExport('pdf')}>
            <i className="bi bi-file-earmark-pdf me-1" /> Export PDF
          </button>
        </div>
      </div>
    </div>
  );
}
