import React from 'react';

const STATUS_STYLE = {
  // Positive / Completed
  Active: 'success',
  Completed: 'success',
  Selected: 'success',
  'Converted to Employee': 'success',
  Accepted: 'success',
  'Verified by HR': 'success',
  Passed: 'success',
  Shortlisted: 'primary',
  Generated: 'info',
  Sent: 'primary',
  'In Progress': 'info',
  // Warning / Pending
  Pending: 'warning',
  'Pending Review': 'warning',
  'Pre-Onboarding': 'warning',
  'Under Review': 'warning',
  'Review Required': 'warning',
  'Re-upload Required': 'warning',
  'On Hold': 'secondary',
  'On Leave': 'warning',
  Draft: 'secondary',
  'Not Started': 'secondary',
  'Assessment Completed': 'info',
  // Negative
  Rejected: 'danger',
  Expired: 'danger',
  Blocked: 'danger',
  Terminated: 'danger',
  Inactive: 'secondary',
  Cancelled: 'secondary',
};

export default function StatusBadge({ status }) {
  const variant = STATUS_STYLE[status] || 'secondary';
  return (
    <span className={`badge bg-${variant}-subtle text-${variant}-emphasis border border-${variant}-subtle fw-medium px-2 py-1`}>
      {status || 'N/A'}
    </span>
  );
}
