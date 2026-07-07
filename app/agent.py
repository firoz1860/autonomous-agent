"""Orchestrates the full autonomous loop: plan -> execute -> reflect -> render."""
from __future__ import annotations

from pathlib import Path

from .document import build_document
from .executor import Executor
from .llm import LLMClient
from .planner import Planner
from .schemas import AgentResponse


class Agent:
    def __init__(self) -> None:
        llm = LLMClient()
        self.planner = Planner(llm)
        self.executor = Executor(llm)

    def handle(self, request: str) -> tuple[AgentResponse, Path]:
        # 1. Plan: decide the document and build a TODO list of sections.
        plan, planner_name = self.planner.plan(request)

        # 2. Execute + 3. self-check each step.
        sections, warnings = self.executor.run(request, plan)

        # 4. Render the Word document.
        document_id, path = build_document(plan, sections)

        summary = (
            f"Produced a {plan.document_type.lower()} titled "
            f"'{plan.document_title}' with {len(plan.steps)} sections "
            f"using the {planner_name} planner."
        )
        response = AgentResponse(
            document_id=document_id,
            summary=summary,
            document_type=plan.document_type,
            document_title=plan.document_title,
            planner=planner_name,
            assumptions=plan.assumptions,
            todo_list=plan.steps,
            document_url=f"/agent/{document_id}/document",
            warnings=warnings,
        )
        return response, path
