import React, { useCallback, useEffect, useState } from 'react';
import { EmptyState, LoadingSpinner } from '../components/FeedbackStates';
import Modal from '../components/Modal';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import api, { downloadAuthenticatedFile, getApiError } from '../services/api';

const OFFER_STATUSES = ['Draft', 'Generated', 'Sent', 'Accepted', 'Rejected', 'Expired'];

export default function OffersPage() {
  const { addToast } = useToast();
  const [offers, setOffers] = useState([]);
  const [candidates, setCandidates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [preview, setPreview] = useState(null);

  const [form, setForm] = useState({
    candidate_id: '',
    designation: '',
    department: '',
    joining_date: new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10),
    salary_annual: '110000',
    salary_currency: 'USD',
    reporting_manager_name: '',
    work_location: 'Head Office / Hybrid',
    terms_and_conditions: '',
  });

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/offers')
      .then((res) => setOffers(res.data || []))
      .catch((err) => addToast(getApiError(err, 'Failed to load offers'), 'danger'))
      .finally(() => setLoading(false));
  }, [addToast]);

  useEffect(() => {
    load();
    api.get('/candidates?page_size=100').then((r) => setCandidates(r.data.items || [])).catch(() => {});
  }, [load]);

  const handleCandidatePick = (cid) => {
    const c = candidates.find((x) => String(x.id) === String(cid));
    setForm((f) => ({
      ...f,
      candidate_id: cid,
      designation: c ? c.applied_position : f.designation,
      department: c ? c.department : f.department,
    }));
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post('/offers', {
        ...form,
        candidate_id: Number(form.candidate_id),
        salary_annual: Number(form.salary_annual),
        generate_files: true,
      });
      addToast('Offer letter generated (DOCX & PDF ready).');
      setShowCreate(false);
      load();
    } catch (err) {
      addToast(getApiError(err, 'Failed to generate offer'), 'danger');
    }
  };

  const handleStatusChange = async (offerId, status) => {
    try {
      await api.patch(`/offers/${offerId}/status`, { status });
      addToast(`Offer status updated to ${status}.`);
      load();
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  const openPreview = async (offerId) => {
    try {
      const r = await api.get(`/offers/${offerId}/preview`);
      setPreview(r.data);
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  return (
    <div>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <div>
          <h4 className="fw-bold mb-0">Automated Offer Letter Generation</h4>
          <p className="text-muted small mb-0">Generate versioned DOCX &amp; PDF offer letters using administrator-approved templates.</p>
        </div>
        <button className="btn btn-sm btn-primary" onClick={() => setShowCreate(true)}>
          <i className="bi bi-file-earmark-plus me-1" /> Generate Offer Letter
        </button>
      </div>

      <div className="hr-card overflow-hidden">
        {loading ? (
          <LoadingSpinner />
        ) : offers.length === 0 ? (
          <EmptyState icon="bi-file-earmark-text" title="No offer letters yet" subtitle="Generate your first DOCX/PDF offer letter." />
        ) : (
          <div className="table-responsive">
            <table className="table table-hover mb-0 hr-table">
              <thead>
                <tr>
                  <th>Offer #</th>
                  <th>Candidate</th>
                  <th>Designation / Dept</th>
                  <th>Compensation</th>
                  <th>Joining Date</th>
                  <th>Status</th>
                  <th className="text-end">Files &amp; Actions</th>
                </tr>
              </thead>
              <tbody>
                {offers.map((o) => (
                  <tr key={o.id}>
                    <td className="font-monospace small fw-semibold">
                      {o.offer_number} <span className="badge bg-light text-muted border">v{o.version}</span>
                    </td>
                    <td>
                      <div className="fw-semibold">{o.candidate_name}</div>
                      <div className="small text-muted">{o.candidate_email}</div>
                    </td>
                    <td>
                      <div>{o.designation}</div>
                      <div className="small text-muted">{o.department}</div>
                    </td>
                    <td className="fw-semibold">{o.salary_currency} {Number(o.salary_annual).toLocaleString()}</td>
                    <td>{o.joining_date}</td>
                    <td>
                      <select
                        className="form-select form-select-sm"
                        style={{ minWidth: 120 }}
                        value={o.status}
                        onChange={(e) => handleStatusChange(o.id, e.target.value)}
                      >
                        {OFFER_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                      </select>
                    </td>
                    <td className="text-end text-nowrap">
                      <button className="btn btn-sm btn-outline-secondary me-1" onClick={() => openPreview(o.id)} title="Preview">
                        <i className="bi bi-eye" />
                      </button>
                      <button
                        className="btn btn-sm btn-outline-danger me-1"
                        onClick={() => downloadAuthenticatedFile(`/offers/${o.id}/download/pdf`, `${o.offer_number}.pdf`)}
                      >
                        PDF
                      </button>
                      <button
                        className="btn btn-sm btn-outline-primary"
                        onClick={() => downloadAuthenticatedFile(`/offers/${o.id}/download/docx`, `${o.offer_number}.docx`)}
                      >
                        DOCX
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create Offer Modal */}
      <Modal
        show={showCreate}
        title="Generate New Offer Letter"
        size="lg"
        onClose={() => setShowCreate(false)}
        footer={
          <>
            <button className="btn btn-sm btn-outline-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button className="btn btn-sm btn-primary" onClick={handleCreate}>Generate DOCX &amp; PDF</button>
          </>
        }
      >
        <form onSubmit={handleCreate}>
          <div className="row g-3">
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Candidate</label>
              <select className="form-select form-select-sm" value={form.candidate_id} onChange={(e) => handleCandidatePick(e.target.value)} required>
                <option value="">-- Select Candidate --</option>
                {candidates.map((c) => (
                  <option key={c.id} value={c.id}>{c.external_candidate_id} — {c.full_name}</option>
                ))}
              </select>
            </div>
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Joining Date</label>
              <input type="date" className="form-control form-control-sm" value={form.joining_date} onChange={(e) => setForm({ ...form, joining_date: e.target.value })} required />
            </div>
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Designation</label>
              <input type="text" className="form-control form-control-sm" value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} required />
            </div>
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Department</label>
              <input type="text" className="form-control form-control-sm" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} required />
            </div>
            <div className="col-md-4">
              <label className="form-label small fw-semibold">Annual Salary</label>
              <input type="number" className="form-control form-control-sm" value={form.salary_annual} onChange={(e) => setForm({ ...form, salary_annual: e.target.value })} required />
            </div>
            <div className="col-md-2">
              <label className="form-label small fw-semibold">Currency</label>
              <input type="text" className="form-control form-control-sm" value={form.salary_currency} onChange={(e) => setForm({ ...form, salary_currency: e.target.value })} />
            </div>
            <div className="col-md-6">
              <label className="form-label small fw-semibold">Reporting Manager</label>
              <input type="text" className="form-control form-control-sm" value={form.reporting_manager_name} onChange={(e) => setForm({ ...form, reporting_manager_name: e.target.value })} />
            </div>
            <div className="col-12">
              <label className="form-label small fw-semibold">HR-Approved Terms &amp; Conditions (optional)</label>
              <textarea
                rows={3}
                className="form-control form-control-sm"
                placeholder="Leave blank to use template placeholder terms."
                value={form.terms_and_conditions}
                onChange={(e) => setForm({ ...form, terms_and_conditions: e.target.value })}
              />
            </div>
          </div>
        </form>
      </Modal>

      {/* Preview Modal */}
      <Modal
        show={Boolean(preview)}
        title={preview ? `Offer Preview — ${preview.offer.offer_number} (v${preview.offer.version})` : ''}
        size="lg"
        onClose={() => setPreview(null)}
      >
        {preview && (
          <div className="p-3 border rounded bg-light">
            <h5 className="fw-bold text-primary mb-0">{preview.fields['{{COMPANY_NAME}}']}</h5>
            <div className="small text-muted mb-3">{preview.fields['{{COMPANY_ADDRESS}}']}</div>
            <div className="fw-bold mb-2">OFFER OF EMPLOYMENT</div>
            <p className="small">Dear <strong>{preview.fields['{{CANDIDATE_NAME}}']}</strong>,</p>
            <p className="small">
              We are pleased to offer you the position of <strong>{preview.fields['{{DESIGNATION}}']}</strong> in{' '}
              <strong>{preview.fields['{{DEPARTMENT}}']}</strong> starting <strong>{preview.fields['{{JOINING_DATE}}']}</strong>{' '}
              at annual compensation of <strong>{preview.fields['{{SALARY_DISPLAY}}']}</strong>.
            </p>
            <div className="small mb-2"><strong>Reporting Manager:</strong> {preview.fields['{{REPORTING_MANAGER}}']}</div>
            <div className="small mb-2"><strong>Status:</strong> <StatusBadge status={preview.offer.status} /></div>
            <hr />
            <div className="small text-muted">{preview.fields['{{TERMS_AND_CONDITIONS}}']}</div>
          </div>
        )}
      </Modal>
    </div>
  );
}
