# Setup & Deployment Guide

## 1. Environment Setup

Copy `.env.example` to `.env` at the repository root and update secrets:
```powershell
Copy-Item .env.example .env
```

Generate a strong JWT secret:
```powershell
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

## 2. Run Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

- Swagger UI: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

## 3. Run Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

- App URL: http://localhost:3000

## 4. Default Development Accounts (when `SEED_SAMPLE_DATA=true`)

| Role | Email | Password |
|---|---|---|
| Super Admin | `admin@enterprise-hr.com` | `Admin@2026!` |
| HR Admin | `hr@enterprise-hr.com` | `HrAdmin@2026!` |
| Document Verification Officer | `officer@enterprise-hr.com` | `DocOfficer@2026!` |
| Department Manager (Engineering) | `manager@enterprise-hr.com` | `Manager@2026!` |

> Change or disable seeded accounts before any production deployment.

## 5. Run Backend Tests (Pytest)

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

## 6. Deployment Preparation

### Backend → Render
1. Push repository to GitHub.
2. Create a new Web Service pointing to `backend/` (or use `backend/render.yaml`).
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Attach a hosted PostgreSQL database and set `DATABASE_URL`, `JWT_SECRET_KEY`, `CORS_ORIGINS`, `SEED_SAMPLE_DATA=false`.

### Frontend → Vercel
1. Import repository in Vercel with Root Directory set to `frontend`.
2. Build command: `npm run build` | Output directory: `dist`.
3. Set environment variable `VITE_API_BASE_URL=https://<your-render-backend>/api/v1`.
4. `frontend/vercel.json` handles React Router SPA rewrites automatically.
