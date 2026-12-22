import React, { useCallback, useEffect, useState } from 'react';
import { EmptyState, LoadingSpinner } from '../components/FeedbackStates';
import Modal from '../components/Modal';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import api, { downloadAuthenticatedFile, getApiError } from '../services/api';

const CATEGORIES = [
  'Resume',
  'Government ID',
  'Educational Certificate',
  'Experience Certificate',
  'Address Proof',
  'Bank Details',
  'Offer Letter',
  'Other HR Document',
];

const VERIFY_STATUSES = [
  'Pending Review',
  'Verified by HR',
  'Rejected',
  'Re-upload Required',
];

export default function DocumentsPage() {
  const { addToast } = useToast();
  const [docs, setDocs] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [catFilter, setCatFilter] = useState('');

  const [showUpload, setShowUpload] = useState(false);
  const [file, setFile] = useState(null);
  const [category, setCategory] = useState('Educational Certificate');
  const [employeeId, setEmployeeId] = useState('');
  const [uploading, setUploading] = useState(false);

  const [selected, setSelected] = useState(null);
  const [verifyStatus, setVerifyStatus] = useState('Verified by HR');
  const [verifyComments, setVerifyComments] = useState('');

  const load = useCallback(() => {
    setLoading(true);
    const params = {};
    if (statusFilter) params.status = statusFilter;
    if (catFilter) params.category = catFilter;
    api
      .get('/documents', { params })
      .then((res) => setDocs(res.data || []))
      .catch((err) => addToast(getApiError(err, 'Failed to load documents'), 'danger'))
      .finally(() => setLoading(false));
  }, [statusFilter, catFilter, addToast]);

  useEffect(() => {
    load();
    api.get('/employees?page_size=100').then((r) => setEmployees(r.data.items || [])).catch(() => {});
  }, [load]);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return addToast('Please choose a file.', 'warning');
    const fd = new FormData();
    fd.append('file', file);
    fd.append('category', category);
    if (employeeId) fd.append('employee_id', employeeId);

    setUploading(true);
    try {
      const res = await api.post('/documents/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
      addToast(
        res.data.is_duplicate
          ? 'Uploaded — WARNING: SHA-256 duplicate detected!'
          : 'Document uploaded and queued for human review.',
        res.data.is_duplicate ? 'warning' : 'success'
      );
      setShowUpload(false);
      setFile(null);
      load();
    } catch (err) {
      addToast(getApiError(err, 'Upload failed'), 'danger');
    } finally {
      setUploading(false);
    }
  };

  const openDoc = async (docId) => {
    try {
      const res = await api.get(`/documents/${docId}`);
      setSelected(res.data);
      setVerifyStatus(res.data.status === 'Verified by HR' ? 'Verified by HR' : 'Verified by HR');
      setVerifyComments(res.data.reviewer_comments || '');
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  const submitVerify = async () => {
    try {
      await api.patch(`/documents/${selected.id}/verify`, {
        status: verifyStatus,
        comments: verifyComments,
      });
      addToast(`Document status updated to ${verifyStatus}.`);
      setSelected(null);
      load();
    } catch (err) {
      addToast(getApiError(err), 'danger');
    }
  };

  return (
    <div>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <div>
          <h4 className="fw-bold mb-0">Smart Document Management &amp; Verification</h4>
          <p className="text-muted small mb-0">
            PyMuPDF &amp; python-docx extraction with SHA-256 duplicate detection. Human review is mandatory for authenticity.
          </p>
        </div>
        <button className="btn btn-sm btn-primary" onClick={() => setShowUpload(true)}>
          <i className="bi bi-cloud-upload me-1" /> Upload Document
        </button>
      </div>

      <div className="alert alert-info py-2 small mb-3">
        <i className="bi bi-shield-exclamation me-2" />
        <strong>Verification Policy:</strong> Automated text extraction never certifies government IDs or certificates as authentic. An authorized HR reviewer or Document Verification Officer must approve documents.
      </div>

      <div className="hr-card p-3 mb-3">
        <div className="row g-2">
          <div className="col-6 col-md-4">
            <select className="form-select form-select-sm" value={catFilter} onChange={(e) => setCatFilter(e.target.value)}>
              <option value="">All Categories</option>
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div className="col-6 col-md-4">
            <select className="form-select form-select-sm" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              {VERIFY_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div className="col-12 col-md-4">
            <button className="btn btn-sm btn-outline-secondary w-100" onClick={() => { setCatFilter(''); setStatusFilter(''); }}>
              Clear Filters
            </button>
          </div>
        </div>
      </div>

      <div className="hr-card overflow-hidden">
        {loading ? (
          <LoadingSpinner />
        ) : docs.length === 0 ? (
          <EmptyState icon="bi-folder2-open" title="No documents uploaded yet" subtitle="Upload PDF, DOCX, JPG, JPEG, or PNG files to begin review." />
        ) : (
          <div className="table-responsive">
            <table className="table table-hover mb-0 hr-table">
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Category</th>
                  <th>Employee</th>
                  <th>Size</th>
                  <th>Flags</th>
                  <th>Status</th>
                  <th className="text-end">Actions</th>
                </tr>
              </thead>
              <tbody>
                {docs.map((d) => (
                  <tr key={d.id}>
                    <td>
                      <div className="fw-semibold">{d.original_filename}</div>
                      <div className="small text-muted font-monospace">SHA-256: {d.sha256_hash.slice(0, 12)}…</div>
                    </td>
                    <td>{d.category}</td>
                    <td>{d.employee_name || <span className="text-muted">Unlinked</span>}</td>
                    <td className="small">{Math.max(1, Math.round(d.file_size_bytes / 1024))} KB</td>
                    <td>
                      {d.is_duplicate && <span className="badge bg-warning text-dark me-1">Duplicate</span>}
                      {d.extraction_warnings?.length > 0 && (
                        <span className="badge bg-light text-dark border">{d.extraction_warnings.length} note(s)</span>
                      )}
                    </td>
                    <td><StatusBadge status={d.status} /></td>
                    <td className="text-end text-nowrap">
                      <button
                        className="btn btn-sm btn-outline-secondary me-1"
                        onClick={() => downloadAuthenticatedFile(`/documents/${d.id}/download`, d.original_filename)}
                        title="Download"
                      >
                        <i className="bi bi-download" />
                      </button>
                      <button className="btn btn-sm btn-outline-primary" onClick={() => openDoc(d.id)}>
                        Review
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Upload Modal */}
      <Modal
        show={showUpload}
        title="Upload Employee Document"
        size="md"
        onClose={() => setShowUpload(false)}
        footer={
          <>
            <button className="btn btn-sm btn-outline-secondary" onClick={() => setShowUpload(false)}>Cancel</button>
            <button className="btn btn-sm btn-primary" onClick={handleUpload} disabled={uploading}>
              {uploading ? 'Uploading & Processing...' : 'Upload Document'}
            </button>
          </>
        }
      >
        <form onSubmit={handleUpload}>
          <div className="mb-3">
            <label className="form-label small fw-semibold">Category</label>
            <select className="form-select" value={category} onChange={(e) => setCategory(e.target.value)}>
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div className="mb-3">
            <label className="form-label small fw-semibold">Link to Employee (optional)</label>
            <select className="form-select" value={employeeId} onChange={(e) => setEmployeeId(e.target.value)}>
              <option value="">-- Select Employee --</option>
              {employees.map((e) => (
                <option key={e.id} value={e.id}>{e.employee_code} — {e.full_name}</option>
              ))}
            </select>
          </div>
          <div className="mb-2">
            <label className="form-label small fw-semibold">File (PDF, DOCX, JPG, JPEG, PNG • max 10 MB)</label>
            <input
              type="file"
              className="form-control"
              accept=".pdf,.docx,.jpg,.jpeg,.png"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              required
            />
          </div>
        </form>
      </Modal>

      {/* Review Modal */}
      <Modal
        show={Boolean(selected)}
        title={selected ? `Document Review — ${selected.original_filename}` : ''}
        size="lg"
        onClose={() => setSelected(null)}
        footer={
          selected && (
            <>
              <button className="btn btn-sm btn-outline-secondary" onClick={() => setSelected(null)}>Close</button>
              <button className="btn btn-sm btn-primary" onClick={submitVerify}>Save Verification Decision</button>
            </>
          )
        }
      >
        {selected && (
          <div>
            {selected.extraction_warnings?.length > 0 && (
              <div className="alert alert-warning py-2 small">
                <div className="fw-semibold mb-1">Smart Processing Notes</div>
                <ul className="mb-0 ps-3">
                  {selected.extraction_warnings.map((w, i) => <li key={i}>{w}</li>)}
                </ul>
              </div>
            )}

            <div className="mb-3">
              <div className="small fw-semibold mb-1">Extracted Text Preview (Informational Only)</div>
              <pre className="p-2 bg-light border rounded small" style={{ maxHeight: 160, overflow: 'auto', whiteSpace: 'pre-wrap' }}>
                {selected.extracted_text || 'No text extracted from this file.'}
              </pre>
            </div>

            <div className="border rounded p-3 mb-3">
              <div className="small fw-bold mb-2">Human Verification Decision</div>
              <div className="row g-2">
                <div className="col-md-5">
                  <label className="form-label small">Status</label>
                  <select className="form-select form-select-sm" value={verifyStatus} onChange={(e) => setVerifyStatus(e.target.value)}>
                    {VERIFY_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                </div>
                <div className="col-md-7">
                  <label className="form-label small">Reviewer Comments</label>
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    value={verifyComments}
                    onChange={(e) => setVerifyComments(e.target.value)}
                    placeholder="Enter verification remarks..."
                  />
                </div>
              </div>
            </div>

            <div className="small fw-bold mb-1">Verification History</div>
            <ul className="list-group list-group-flush border rounded">
              {(selected.verifications || []).map((v) => (
                <li key={v.id} className="list-group-item small d-flex justify-content-between">
                  <div>
                    <StatusBadge status={v.new_status} /> <span className="ms-2">{v.comments}</span>
                  </div>
                  <span className="text-muted">{v.reviewer_email}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </Modal>
    </div>
  );
}
