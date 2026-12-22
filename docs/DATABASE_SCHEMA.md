# Database Schema (`m3_*` Prefix)

All tables use SQLAlchemy 2.0 cross-compatible types, working identically on **PostgreSQL** (production) and **SQLite** (standalone local/test).

| Table | Purpose | Key Constraints / Indexes |
|---|---|---|
| `m3_roles` | RBAC roles (`super_admin`, `hr_admin`, `doc_officer`, `dept_manager`) | Unique `name` |
| `m3_users` | Authenticated system users | Unique `email`, FK `role_id`, FK `department_id` |
| `m3_departments` | Organizational departments | Unique `code`, Unique `name` |
| `m3_designations` | Job titles & levels per department | Unique `(title, department_id)` |
| `m3_candidates` | Integration reference + M1/M2 read-only scores + M3 admin status | Unique `external_candidate_id`, index `(department, final_selection_status)` |
| `m3_candidate_history` | Cross-module timeline of candidate updates | FK `candidate_id` (CASCADE) |
| `m3_employees` | Core employee directory records | Unique `employee_code`, Unique `email`, FK `candidate_id` |
| `m3_employee_history` | Audit trail for employee updates | FK `employee_id` (CASCADE) |
| `m3_onboardings` | Master onboarding tracker per candidate/employee | Unique `candidate_id`, Unique `employee_id` |
| `m3_onboarding_tasks` | Individual 11-step onboarding tasks & deadlines | FK `onboarding_id` (CASCADE), index `due_date`, `status` |
| `m3_employee_documents` | Stored document metadata, extracted text, warnings, status | Index `sha256_hash`, Unique `stored_filename` |
| `m3_document_verifications` | Human verification history log | FK `document_id` (CASCADE) |
| `m3_offer_letters` | Versioned DOCX/PDF offer letter records | Unique `offer_number`, FK `candidate_id` |
| `m3_notifications` | In-app notifications & unread state | Index `is_read`, `target_role`, `user_id` |
| `m3_audit_logs` | Immutable administrative action log | Index `action`, `entity_type`, `created_at` |

## Migrations (Alembic)

```bash
cd backend
alembic upgrade head
```
