"""Step execution: draft each planned section, then self-check the result.

For every step the agent asks the model to write that one section. If the LLM
is unavailable, or a section comes back empty, a deterministic writer fills in
structured mock content so the final document is always complete. A final
reflection pass re-runs any section that failed the self-check.
"""
from __future__ import annotations

from .llm import LLMClient, LLMUnavailable
from .schemas import Plan, PlanStep

_WRITER_SYSTEM = """You are a professional business writer. Write the content
for a single section of a {doc_type} titled "{title}" for this audience:
{audience}. Write clear, well-structured prose (use short paragraphs and bullet
points where helpful). Do NOT repeat the section heading, do NOT add other
sections, and do NOT use markdown headers. Where specific data is unknown, use
realistic, clearly-labelled placeholder values."""

_MIN_SECTION_CHARS = 40


class Executor:
    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm = llm or LLMClient()

    def run(self, request: str, plan: Plan) -> tuple[dict[str, str], list[str]]:
        """Execute every step. Return (section_text_by_heading, warnings)."""
        content: dict[str, str] = {}
        warnings: list[str] = []

        for step in plan.steps:
            text = self._draft(request, plan, step)
            if not self._passes_check(text):
                # Reflection/self-check: recover a weak or empty section.
                text = self._mock_section(request, plan, step)
                step.status = "recovered"
                warnings.append(f"Section '{step.section}' filled by fallback writer.")
            else:
                step.status = "done"
            content[step.section] = text

        return content, warnings

    def _draft(self, request: str, plan: Plan, step: PlanStep) -> str:
        if not self.llm.available():
            return self._mock_section(request, plan, step)
        system = _WRITER_SYSTEM.format(
            doc_type=plan.document_type,
            title=plan.document_title,
            audience=plan.audience,
        )
        user = (
            f"Original request: {request}\n\n"
            f"Section to write: {step.section}\n"
            f"Guidance: {step.instruction}"
        )
        try:
            return self.llm.chat_text(system, user).strip()
        except LLMUnavailable:
            return ""

    @staticmethod
    def _passes_check(text: str) -> bool:
        return bool(text) and len(text.strip()) >= _MIN_SECTION_CHARS

    @staticmethod
    def _mock_section(request: str, plan: Plan, step: PlanStep) -> str:
        """Deterministic, structured filler so the document is never empty."""
        section = step.section
        base = (
            f"This section addresses the '{section}' of the {plan.document_type.lower()} "
            f"prepared in response to the request: \"{request}\"."
        )
        bullets = {
            "Executive Summary": [
                "Purpose and expected outcome of this document.",
                "Key recommendation at a glance.",
                "Estimated effort and timeline (placeholder: 6-8 weeks).",
            ],
            "Action Items": [
                "Owner TBD - deliverable due by [date].",
                "Owner TBD - follow-up required.",
            ],
            "Timeline & Milestones": [
                "Phase 1 - Discovery (Weeks 1-2).",
                "Phase 2 - Build (Weeks 3-6).",
                "Phase 3 - Review & handover (Weeks 7-8).",
            ],
        }
        lines = [base]
        for bullet in bullets.get(section, [
            f"Primary considerations for {section.lower()}.",
            "Supporting detail and rationale.",
            "Assumptions and dependencies noted where information was missing.",
        ]):
            lines.append(f"- {bullet}")
        return "\n".join(lines)
