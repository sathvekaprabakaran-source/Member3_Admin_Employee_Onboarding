"""
Reusable integration client for Member 2 (Practical Assessment & AI Code Evaluation).
External URLs and API keys are strictly read from environment variables.
When USE_MOCK_INTEGRATIONS=true, returns deterministic mock results so Member 3
can be developed and tested independently before Member 2 is deployed.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List

import httpx

from app.core.config import settings


def get_mock_member2_assessments() -> List[Dict[str, Any]]:
    now = datetime.now(timezone.utc).isoformat()
    return [
        {
            "candidate_id": "CAND-2026-1001",
            "assessment_status": "Completed",
            "code_evaluation_score": 93.0,
            "assessment_result": "Passed",
            "assessed_at": now,
            "feedback_summary": "Clean async FastAPI architecture, strong SQL indexing and unit tests.",
        },
        {
            "candidate_id": "CAND-2026-1002",
            "assessment_status": "Completed",
            "code_evaluation_score": 84.5,
            "assessment_result": "Passed",
            "assessed_at": now,
            "feedback_summary": "Well-structured component specs and strong accessibility coverage.",
        },
        {
            "candidate_id": "CAND-2026-1003",
            "assessment_status": "Completed",
            "code_evaluation_score": 89.0,
            "assessment_result": "Passed",
            "assessed_at": now,
            "feedback_summary": "Solid IaC module design and automated rollback pipeline.",
        },
        {
            "candidate_id": "CAND-2026-1004",
            "assessment_status": "In Progress",
            "code_evaluation_score": None,
            "assessment_result": "Pending",
            "assessed_at": None,
            "feedback_summary": "HR case study evaluation scheduled.",
        },
        {
            "candidate_id": "CAND-2026-1005",
            "assessment_status": "Completed",
            "code_evaluation_score": 71.0,
            "assessment_result": "Review Required",
            "assessed_at": now,
            "feedback_summary": "Accurate financial model; SQL query optimization could improve.",
        },
    ]


class Member2Client:
    def __init__(self) -> None:
        self.base_url = settings.MEMBER2_API_BASE_URL.rstrip("/")
        self.api_key = settings.MEMBER2_API_KEY
        self.timeout = settings.INTEGRATION_TIMEOUT_SECONDS

    def _headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        return headers

    async def fetch_assessment_results(self) -> Dict[str, Any]:
        if settings.USE_MOCK_INTEGRATIONS:
            return {
                "mode": "mock",
                "source": "member2_mock",
                "items": get_mock_member2_assessments(),
            }
        url = f"{self.base_url}/assessments/results"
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
                "error": f"Member 2 API unavailable: {exc}",
                "items": [],
            }
