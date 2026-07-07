"""Autonomous planning: turn a request into a document plan + TODO list.

Planning happens in two tiers:

1. **LLM planner** - asks the model to classify the document type and emit an
   ordered TODO list of sections, plus the assumptions it made to resolve any
   ambiguity in the request.
2. **Deterministic fallback** - keyword heuristics that pick a document type
   and a sensible section outline. Used automatically when no model is
   configured or the LLM call fails, so ambiguous requests still get a plan.
"""
from __future__ import annotations

from .llm import LLMClient, LLMUnavailable
from .schemas import Plan, PlanStep

_PLANNER_SYSTEM = """You are an autonomous document-generation agent.
Given a user request, decide the single most appropriate business document to
produce and design an execution plan for writing it.

Return ONLY a JSON object with this exact shape:
{
  "document_type": "<e.g. Project Plan, Business Report, Proposal, SOP, Technical Design, Meeting Minutes>",
  "document_title": "<concise title>",
  "audience": "<who reads this>",
  "assumptions": ["<assumption you made to resolve missing or conflicting info>"],
  "steps": [
    {"id": 1, "title": "<short step name>", "section": "<section heading in the doc>",
     "instruction": "<what to write for this section>"}
  ]
}
Rules: produce 4-7 steps, each mapping to one document section. If the request
is ambiguous or missing details, make reasonable assumptions and record them in
"assumptions". Order steps the way the final document should read."""

# Document templates for the deterministic fallback, keyed by trigger words.
_TEMPLATES: list[tuple[tuple[str, ...], str, list[str]]] = [
    (
        ("proposal", "pitch", "offer", "quote"),
        "Business Proposal",
        ["Executive Summary", "Problem Statement", "Proposed Solution",
         "Scope & Deliverables", "Timeline & Pricing", "Next Steps"],
    ),
    (
        ("meeting", "minutes", "standup", "sync"),
        "Meeting Minutes",
        ["Meeting Details", "Attendees", "Agenda", "Discussion Summary",
         "Decisions", "Action Items"],
    ),
    (
        ("sop", "procedure", "runbook", "process", "onboarding"),
        "Standard Operating Procedure",
        ["Purpose", "Scope", "Roles & Responsibilities", "Procedure Steps",
         "Safety & Compliance", "Revision History"],
    ),
    (
        ("design", "architecture", "technical", "system", "api"),
        "Technical Design Document",
        ["Overview", "Goals & Non-Goals", "Architecture", "Data Model",
         "Trade-offs & Alternatives", "Rollout Plan"],
    ),
    (
        ("report", "analysis", "review", "quarterly", "performance"),
        "Business Report",
        ["Executive Summary", "Background", "Key Findings", "Analysis",
         "Recommendations", "Appendix"],
    ),
    (
        ("spec", "product", "feature", "requirements", "prd"),
        "Product Specification",
        ["Summary", "Objectives", "User Stories", "Functional Requirements",
         "Success Metrics", "Open Questions"],
    ),
]

_DEFAULT_SECTIONS = [
    "Executive Summary", "Objectives", "Plan of Action",
    "Timeline & Milestones", "Risks & Assumptions", "Next Steps",
]


class Planner:
    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm = llm or LLMClient()

    def plan(self, request: str) -> tuple[Plan, str]:
        """Return (plan, planner_name)."""
        if self.llm.available():
            try:
                return self._llm_plan(request), "llm"
            except (LLMUnavailable, KeyError, ValueError):
                # Fall through to the deterministic planner on any failure.
                pass
        return self._fallback_plan(request), "deterministic-fallback"

    def _llm_plan(self, request: str) -> Plan:
        data = self.llm.chat_json(_PLANNER_SYSTEM, request)
        steps = [
            PlanStep(
                id=int(s.get("id", i + 1)),
                title=str(s["title"]),
                section=str(s.get("section", s["title"])),
                instruction=str(s.get("instruction", "")),
            )
            for i, s in enumerate(data["steps"])
        ]
        if not steps:
            raise ValueError("LLM returned no steps")
        return Plan(
            document_type=str(data["document_type"]),
            document_title=str(data.get("document_title", "Untitled Document")),
            audience=str(data.get("audience", "General business stakeholders")),
            assumptions=[str(a) for a in data.get("assumptions", [])],
            steps=steps,
        )

    def _fallback_plan(self, request: str) -> Plan:
        text = request.lower()
        doc_type, sections = "Project Plan", _DEFAULT_SECTIONS
        for triggers, name, template_sections in _TEMPLATES:
            if any(word in text for word in triggers):
                doc_type, sections = name, template_sections
                break

        title = self._derive_title(request, doc_type)
        steps = [
            PlanStep(
                id=i + 1,
                title=f"Draft {section}",
                section=section,
                instruction=(
                    f"Write the '{section}' section of a {doc_type.lower()} "
                    f"addressing: {request}"
                ),
            )
            for i, section in enumerate(sections)
        ]
        assumptions = [
            "Specific figures and names not supplied in the request are "
            "represented with clearly-labelled placeholder values.",
            f"The most fitting document type for this request is a {doc_type}.",
        ]
        return Plan(
            document_type=doc_type,
            document_title=title,
            assumptions=assumptions,
            steps=steps,
        )

    @staticmethod
    def _derive_title(request: str, doc_type: str) -> str:
        cleaned = request.strip().rstrip(".")
        snippet = cleaned[:60] + ("…" if len(cleaned) > 60 else "")
        return f"{doc_type}: {snippet[0].upper() + snippet[1:]}"
