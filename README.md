# Member 3 — Enterprise Admin Dashboard & Employee Onboarding Management System

Complete, independently runnable, integration-ready **Member 3** module for the three-member AI-powered Recruitment and Employee Management System.

## Modules Included

- **Executive Admin Dashboard** — 12 live database KPIs, date/department filters, 5 Recharts visualizations, pending tasks, and recent activity.
- **Candidate Management** — Clearly separates read-only Member 1 AI resume screening and Member 2 practical assessment data from Member 3 HR status & remarks.
- **Intelligent Employee Onboarding** — 11-step onboarding workflow, task deadlines, overdue badges, live progress tracking.
- **Smart Document Management & Verification** — PDF (PyMuPDF) & DOCX (python-docx) text extraction, magic-byte validation, SHA-256 duplicate detection, required checklist, and mandatory human verification workflow.
- **Automated Offer Letter Generation** — DOCX template generation, ReportLab PDF export, preview, versioning, and status tracking.
- **Employee Directory** — Profile views, status management, department/manager assignment, and activity history.
- **Workforce Analytics & Reports** — Live KPIs with CSV, Excel (`.xlsx`), and PDF exports.
- **Departments & Designations** — Full CRUD & activation toggles.
- **Role-Based Access Control (RBAC)** — Backend-enforced permissions for Super Admin, HR Admin, Document Verification Officer, and Department Manager.
- **Notifications & Audit Logging** — In-app notifications, WebSocket live updates, optional SMTP email, and immutable audit logs.
- **Integration Layer** — Documented REST contracts, mock integration clients for independent testing, and `m3_` table prefixing for shared PostgreSQL compatibility.

## Quick Start

See [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md) and [docs/INTEGRATION_GUIDE.md](docs/INTEGRATION_GUIDE.md).

## Documentation

- [API Documentation](docs/API_DOCUMENTATION.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [Integration Guide](docs/INTEGRATION_GUIDE.md)
- [Setup & Deployment Guide](docs/SETUP_GUIDE.md)
