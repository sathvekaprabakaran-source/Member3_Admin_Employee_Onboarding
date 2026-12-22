"""
Reusable integration client for Member 1 (Recruitment & AI Resume Screening).
External URLs and API keys are strictly read from environment variables.
When USE_MOCK_INTEGRATIONS=true, returns deterministic mock records so Member 3
can be developed and tested independently before Member 1 is deployed.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List

import httpx

from app.core.config import settings


def get_mock_member1_candidates() -> List[Dict[str, Any]]:
    now = datetime.now(timezone.utc).isoformat()
    return [
        {
            "candidate_id": "CAND-2026-1001",
            "full_name": "Aarav Mehta",
            "email": "aarav.mehta@example.com",
            "phone": "+1-555-0141",
            "applied_position": "Senior Backend Engineer",
            "department": "Engineering",
            "resume_filename": "Aarav_Mehta_Resume.pdf",
            "resume_url": None,
            "resume_summary": "6 years Python, FastAPI, PostgreSQL, distributed microservices.",
            "experience_years": 6.0,
            "skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"],
            "screening_score": 91.5,
            "screening_result": "Shortlisted",
            "screened_at": now,
        },
        {
            "candidate_id": "CAND-2026-1002",
            "full_name": "Maya Lin",
            "email": "maya.lin@example.com",
            "phone": "+1-555-0142",
            "applied_position": "Product Designer",
            "department": "Product & Design",
            "resume_filename": "Maya_Lin_Portfolio.pdf",
            "resume_url": None,
            "resume_summary": "4.5 years enterprise SaaS UX/UI systems, Figma, design tokens.",
            "experience_years": 4.5,
            "skills": ["Figma", "Design Systems", "Prototyping", "Accessibility"],
            "screening_score": 86.0,
            "screening_result": "Shortlisted",
            "screened_at": now,
        },
        {
            "candidate_id": "CAND-2026-1003",
            "full_name": "Daniel Brooks",
            "email": "daniel.brooks@example.com",
            "phone": "+1-555-0143",
            "applied_position": "Cloud DevOps Engineer",
            "department": "Engineering",
            "resume_filename": "Daniel_Brooks_CV.pdf",
            "resume_url": None,
            "resume_summary": "5 years AWS, Terraform, Kubernetes, CI/CD observability.",
            "experience_years": 5.0,
            "skills": ["AWS", "Kubernetes", "Terraform", "GitHub Actions"],
            "screening_score": 88.2,
            "screening_result": "Shortlisted",
            "screened_at": now,
        },
        {
            "candidate_id": "CAND-2026-1004",
            "full_name": "Sofia Alvarez",
            "email": "sofia.alvarez@example.com",
            "phone": "+1-555-0144",
            "applied_position": "People Operations Specialist",
            "department": "Human Resources",
            "resume_filename": "Sofia_Alvarez_HR.pdf",
            "resume_url": None,
            "resume_summary": "3.5 years talent onboarding, HR compliance, employee experience.",
            "experience_years": 3.5,
            "skills": ["Onboarding", "HRIS", "Compliance", "Employee Relations"],
            "screening_score": 83.0,
            "screening_result": "Shortlisted",
            "screened_at": now,
        },
        {
            "candidate_id": "CAND-2026-1005",
            "full_name": "Liam O'Connor",
            "email": "liam.oconnor@example.com",
            "phone": "+1-555-0145",
            "applied_position": "Financial Analyst",
            "department": "Finance",
            "resume_filename": "Liam_OConnor_Resume.pdf",
            "resume_url": None,
            "resume_summary": "4 years FP&A, SaaS unit economics, SQL, variance reporting.",
            "experience_years": 4.0,
            "skills": ["FP&A", "Excel", "SQL", "Forecasting"],
            "screening_score": 79.4,
            "screening_result": "Shortlisted",
            "screened_at": now,
        },
    ]


class Member1Client:
    def __init__(self) -> None:
        self.base_url = settings.MEMBER1_API_BASE_URL.rstrip("/")
        self.api_key = settings.MEMBER1_API_KEY
        self.timeout = settings.INTEGRATION_TIMEOUT_SECONDS

    def _headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        return headers

    async def fetch_screened_candidates(self) -> Dict[str, Any]:
        if settings.USE_MOCK_INTEGRATIONS:
            return {
                "mode": "mock",
                "source": "member1_mock",
                "items": get_mock_member1_candidates(),
            }
        url = f"{self.base_url}/candidates/screened"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, headers=self._headers())
                resp.raise_for_status()
                data = resp.json()
                items = data if isinstance(data, list) else data.get("items", [])
                return {"mode": "live", "source": url, "items": items}
        except httpx.HTTPError as exc:
            return {
                "mode": "live",
                "source": url,
                "error": f"Member 1 API unavailable: {exc}",
                "items": [],
            }
