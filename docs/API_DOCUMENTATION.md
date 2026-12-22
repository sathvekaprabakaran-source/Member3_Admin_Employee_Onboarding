# API Documentation Summary

Interactive Swagger UI is automatically served by FastAPI at:
- `http://localhost:8000/docs`
- `http://localhost:8000/redoc`

All endpoints are prefixed with `/api/v1` (except `/` and `/health`).

| Module | Endpoint Prefix | Key Operations |
|---|---|---|
| Auth | `/auth` | `POST /login`, `POST /refresh`, `GET /me` |
| Users & Roles | `/users` | `GET /roles`, `GET ""`, `POST ""`, `PATCH /{id}` (Super Admin) |
| Dashboard | `/dashboard` | `GET /summary` (live KPIs, charts, tasks, activities) |
| Candidates | `/candidates` | `GET ""`, `GET /{id}`, `PATCH /{id}/admin-status` |
| Integrations | `/integrations` | `GET /status`, `POST /member1/candidates`, `POST /member2/assessments`, `POST /sync` |
| Departments | `/departments`, `/designations` | `GET`, `POST`, `PATCH /{id}` |
| Employees | `/employees` | `GET ""`, `GET /{id}`, `POST ""`, `PATCH /{id}` |
| Onboarding | `/onboarding` | `GET ""`, `GET /{id}`, `POST ""`, `PATCH /{id}`, `POST /{id}/tasks`, `PATCH /{id}/tasks/{task_id}` |
| Documents | `/documents` | `GET /meta`, `GET ""`, `GET /checklist/{employee_id}`, `POST /upload`, `GET /{id}`, `GET /{id}/download`, `PATCH /{id}/verify` |
| Offer Letters | `/offers` | `GET ""`, `GET /{id}`, `GET /{id}/preview`, `POST ""`, `POST /{id}/generate`, `PATCH /{id}/status`, `GET /{id}/download/{pdf\|docx}` |
| Notifications | `/notifications` | `GET ""`, `GET /unread-count`, `PATCH /{id}/read`, `POST /mark-all-read`, `WS /ws` |
| Reports | `/reports` | `GET /analytics`, `GET /export?report_type=&fmt={csv\|excel\|pdf}` |
| Audit Logs | `/audit-logs` | `GET ""` (Super Admin, HR Admin) |
