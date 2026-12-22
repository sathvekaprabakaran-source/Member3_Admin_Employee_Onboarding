# Integration Guide — Member 3 with Member 1 & Member 2

> **Status:** Member 3 is **independently complete and tested using mock integrations**. Live integration with Member 1 and Member 2 has **not** yet been executed because those modules are developed separately.

## 1. Overall Three-Member Architecture

```text
Member 1 (Recruitment & AI Resume Screening)
   │  POST /api/v1/integrations/member1/candidates  (or pull GET /candidates/screened)
   ▼
Member 2 (Practical Assessment & AI Code Evaluation)
   │  POST /api/v1/integrations/member2/assessments (or pull GET /assessments/results)
   ▼
Member 3 (Admin Dashboard, Offer Letters, Documents & Employee Onboarding)
   ├── Manages: Employees, Departments, Designations, Onboarding, Documents, Offers, Audit Logs
   └── Preserves (read-only): Member 1 screening scores & Member 2 code evaluation scores
```

## 2. Module Responsibilities & Data Ownership

| Entity / Data | Owner Module | Member 3 Access |
|---|---|---|
| Job postings, resumes, AI screening score/result | Member 1 | Read-only reference (`m1_*` columns) |
| Practical assessments, code eval score/result | Member 2 | Read-only reference (`m2_*` columns) |
| Candidate admin status, HR remarks | Member 3 | Full read/write |
| Employees, Departments, Designations | Member 3 | Full read/write |
| Onboarding workflows & tasks | Member 3 | Full read/write |
| Documents & human verification history | Member 3 | Full read/write |
| Offer letters & templates | Member 3 | Full read/write |
| Users, Roles, Notifications, Audit Logs | Member 3 | Full read/write |

## 3. Shared Identifiers

- **Candidate ID:** Use a single stable string identifier (`external_candidate_id`, e.g., `CAND-2026-1001`) across Members 1, 2, and 3.
- **Employee ID:** Generated uniquely by Member 3 (`employee_code`, e.g., `EMP-2026-0001`).

## 4. REST API Integration Contracts

### 4.1 Member 1 → Member 3 (Push Candidate + AI Screening Result)
`POST /api/v1/integrations/member1/candidates`  
Headers: `Authorization: Bearer <JWT>` (role: `super_admin` or `hr_admin`)

```json
{
  "candidate_id": "CAND-2026-1001",
  "full_name": "Aarav Mehta",
  "email": "aarav.mehta@example.com",
  "phone": "+1-555-0141",
  "applied_position": "Senior Backend Engineer",
  "department": "Engineering",
  "resume_filename": "Aarav_Mehta_Resume.pdf",
  "resume_summary": "6 years Python, FastAPI, PostgreSQL",
  "experience_years": 6.0,
  "skills": ["Python", "FastAPI", "PostgreSQL"],
  "screening_score": 91.5,
  "screening_result": "Shortlisted",
  "screened_at": "2026-12-22T10:00:00Z"
}
```

### 4.2 Member 2 → Member 3 (Push Practical Assessment Result)
`POST /api/v1/integrations/member2/assessments`  
Headers: `Authorization: Bearer <JWT>`

```json
{
  "candidate_id": "CAND-2026-1001",
  "assessment_status": "Completed",
  "code_evaluation_score": 93.0,
  "assessment_result": "Passed",
  "assessed_at": "2026-12-22T14:30:00Z",
  "feedback_summary": "Clean async architecture and strong SQL indexing."
}
```

### 4.3 Member 3 Pull Sync (Mock or Live)
`POST /api/v1/integrations/sync`  
- Calls `Member1Client.fetch_screened_candidates()` (`{MEMBER1_API_BASE_URL}/candidates/screened`)
- Calls `Member2Client.fetch_assessment_results()` (`{MEMBER2_API_BASE_URL}/assessments/results`)
- Gracefully reports `member1_error` / `member2_error` if either service is unreachable.

## 5. Switching from Mock Integrations to Live APIs

In `.env`:
```env
USE_MOCK_INTEGRATIONS=false
MEMBER1_API_BASE_URL=https://member1-api.example.com/api/v1
MEMBER1_API_KEY=<shared_service_key>
MEMBER2_API_BASE_URL=https://member2-api.example.com/api/v1
MEMBER2_API_KEY=<shared_service_key>
INTEGRATION_TIMEOUT_SECONDS=10
```
No source code edits are required.

## 6. Database Compatibility & Prefixing

All Member 3 tables use the `m3_` prefix (`m3_roles`, `m3_users`, `m3_departments`, `m3_designations`, `m3_candidates`, `m3_candidate_history`, `m3_employees`, `m3_employee_history`, `m3_onboardings`, `m3_onboarding_tasks`, `m3_employee_documents`, `m3_document_verifications`, `m3_offer_letters`, `m3_notifications`, `m3_audit_logs`) so they can coexist safely inside a **shared PostgreSQL database** without conflicting with Member 1 or Member 2 tables.

## 7. Mounting Member 3 FastAPI Routers into a Combined Backend

```python
from app.api import (
    auth, users, dashboard, candidates, integrations,
    departments, employees, onboarding, documents, offers,
    notifications, reports, audit
)

for r in [auth, users, dashboard, candidates, integrations,
          departments, employees, onboarding, documents, offers,
          notifications, reports, audit]:
    combined_app.include_router(r.router, prefix="/api/v1")
```

## 8. Mounting Member 3 React Pages into a Combined Frontend

1. Copy `frontend/src/pages/*`, `components/*`, `layouts/MainLayout.jsx`, `services/api.js`, `context/*`, and `assets/custom.css`.
2. Mount routes inside the combined `<Routes>` under a prefix such as `/admin/*` or `/` (updating `to` paths in `MainLayout.jsx`).
3. Ensure `VITE_API_BASE_URL` points to the backend `/api/v1`.

## 9. Authentication Strategy

- Standard Bearer JWT (`HS256`, `PyJWT`).
- Access token contains `sub`, `email`, `role`, `type="access"`.
- For shared SSO across all 3 modules, configure the exact same `JWT_SECRET_KEY` and `JWT_ALGORITHM` across services.

## 10. Common Integration Errors & Solutions

- **401 Unauthorized on webhook push:** Ensure Member 1/2 obtains a valid JWT with `super_admin` or `hr_admin` role.
- **CORS blocked in browser:** Add the combined frontend origin to `CORS_ORIGINS` in `.env`.
- **Member 1/2 unreachable:** `POST /api/v1/integrations/sync` returns HTTP 200 with `member1_error` / `member2_error` details instead of crashing.
- **Table collision on shared DB:** Keep the `m3_` table prefix when running Alembic migrations (`alembic upgrade head`).
