from __future__ import annotations

from verirag import checks as _checks  # noqa: F401  registers builtins
from verirag.llm import LLMClient, optional_notes, resolve_client
from verirag.models import Assessment, AuditRequest, AuditResult, CheckFinding, ToulminNode, Verdict
from verirag.plugins import CheckContext, CheckRegistry, default_registry

_ROLE_MAP = {
    "claim": ["C8", "C9", "C3"],
    "data": ["C1", "C2", "C6"],
    "warrant": ["C8", "C9", "C11"],
    "qualifier": ["C6", "C2"],
    "rebuttal": ["C2", "C9"],
    "backing": ["C1", "C6"],
}


def _worst(assessments: list[Assessment]) -> Assessment:
    if Assessment.FALSIFIED in assessments:
        return Assessment.FALSIFIED
    if Assessment.WEAK in assessments:
        return Assessment.WEAK
    return Assessment.STRONG


def synthesize_toulmin(findings: list[CheckFinding]) -> list[ToulminNode]:
    by_id = {f.check_id: f for f in findings}
    mapped = {i for ids in _ROLE_MAP.values() for i in ids}
    extras = [f.check_id for f in findings if f.check_id not in mapped]
    nodes: list[ToulminNode] = []
    for role, ids in _ROLE_MAP.items():
        linked = [i for i in ids if i in by_id]
        if role == "claim":
            linked = linked + extras
        assessments = [by_id[i].assessment for i in linked] or [Assessment.STRONG]
        worst = _worst(assessments)
        notes = "; ".join(by_id[i].rationale for i in linked if by_id[i].assessment != Assessment.STRONG)
        nodes.append(
            ToulminNode(
                role=role,
                assessment=worst,
                linked_checks=linked,
                note=notes or "No undermining findings mapped to this node.",
            )
        )
    return nodes


def decide(nodes: list[ToulminNode]) -> Verdict:
    if any(n.assessment == Assessment.FALSIFIED for n in nodes):
        return Verdict.REFUTES
    return Verdict.SUPPORTS


def build_trail(verdict: Verdict, findings: list[CheckFinding], nodes: list[ToulminNode], query: str) -> list[str]:
    steps = [
        "Loaded Veritable subset (C1, C2, C3, C6, C8, C9, C11) plus any registered plugins.",
        f"User query: {query or '(none — full audit)'}",
        *[
            f"{f.check_id} {f.name}: {f.assessment.value} — {f.rationale}"
            for f in findings
        ],
        *[
            f"Toulmin {n.role}: {n.assessment.value} (checks {', '.join(n.linked_checks) or '—'})"
            for n in nodes
        ],
        "Decision rule: any Falsified Toulmin node => Refutes (Mohole et al., §3.5).",
        f"Verdict: {verdict.value}",
    ]
    return steps


def audit(
    summary: str | None = None,
    source_text: str = "",
    query: str = "",
    use_llm: bool = False,
    request: AuditRequest | None = None,
    registry: CheckRegistry | None = None,
    llm_client: LLMClient | None = None,
) -> AuditResult:
    if request is not None:
        summary = request.summary
        source_text = request.source_text
        query = request.query
        use_llm = request.use_llm
    if not summary or not summary.strip():
        raise ValueError("summary is required")
    if query:
        # Granular query: bias sentence selection toward matching lines (still audit full texts).
        pass
    ctx = CheckContext(summary=summary, source_text=source_text, query=query)
    reg = registry or default_registry
    findings = reg.run_all(ctx)
    if query:
        q = query.lower()
        for f in findings:
            if q in f.name.lower() or q in f.check_id.lower() or q in f.rationale.lower():
                f.details = {**f.details, "query_match": True}
    nodes = synthesize_toulmin(findings)
    verdict = decide(nodes)
    client = resolve_client(use_llm, llm_client)
    notes = optional_notes(client, summary, source_text, findings)
    return AuditResult(
        verdict=verdict,
        query=query,
        findings=findings,
        toulmin=nodes,
        trail=build_trail(verdict, findings, nodes, query),
        llm_notes=notes,
        source_chars=len(source_text),
    )
