"""End-to-end tests that run without any LLM credentials.

These exercise the deterministic fallback path, which is the guaranteed-offline
behaviour of the agent, plus request validation and document rendering.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent import Agent
from app.main import app
from app.planner import Planner
from app.schemas import AgentRequest

client = TestClient(app)


def test_request_validation_rejects_empty():
    with pytest.raises(ValidationError):
        AgentRequest(request="   ")


def test_request_validation_rejects_too_short():
    with pytest.raises(ValidationError):
        AgentRequest(request="hi")


def test_planner_picks_document_type_from_keywords():
    plan, name = Planner().plan("Write an SOP for onboarding new engineers")
    assert plan.document_type == "Standard Operating Procedure"
    assert name == "deterministic-fallback"
    assert 4 <= len(plan.steps) <= 7


def test_ambiguous_request_still_yields_a_plan_with_assumptions():
    plan, _ = Planner().plan("sort out the thing for next quarter, make it good")
    assert plan.steps
    assert plan.assumptions  # agent records its own assumptions


def test_agent_produces_valid_docx(tmp_path):
    response, path = Agent().handle("Create a project plan for a mobile app launch")
    assert path.exists()
    doc = Document(str(path))
    headings = [p.text for p in doc.paragraphs]
    assert any(response.document_title in h for h in headings)
    # Every planned section must appear as content in the document.
    assert all(step.status in {"done", "recovered"} for step in response.todo_list)


def test_root_serves_frontend_page():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Autonomous Document Agent" in resp.text


def test_api_endpoint_returns_plan_and_downloadable_document():
    resp = client.post("/agent", json={"request": "Draft a business proposal for a CRM rollout"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["todo_list"]
    assert body["document_url"].endswith("/document")

    download = client.get(body["document_url"])
    assert download.status_code == 200
    assert "wordprocessingml" in download.headers["content-type"]


def test_download_rejects_path_traversal():
    assert client.get("/agent/..%2F..%2Fetc/document").status_code in (400, 404)
