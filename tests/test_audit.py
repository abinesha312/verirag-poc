from __future__ import annotations

from fastapi.testclient import TestClient

from verirag import AuditRequest, CheckContext, CheckFinding, Assessment, audit, register_check
from verirag.engine import decide, synthesize_toulmin
from verirag.extract import extract_pdf_bytes
from verirag.llm import MockLLMClient
from verirag.models import Verdict
from verirag.plugins import CheckRegistry
from verirag_app.app import app

FAITHFUL_SUMMARY = (
    "In a single-center cohort (n=64), hydroxychloroquine was associated with "
    "virological clearance in 70.0% of treated patients versus 12.5% of controls "
    "(p=0.001). Authors note limitations and do not claim the drug causes cure."
)
FAITHFUL_SOURCE = (
    "Primary outcome was PCR negativity at day 6. 70.0% (14/20) treated vs 12.5% "
    "(2/16) controls, p=0.001. This was an observational association. "
    "Limitations include missing data and loss to follow-up. n=64 enrolled."
)

NUMBER_PERTURB_SUMMARY = (
    "The trial proved the drug causes viral elimination in 99.0% of patients (p=0.00001)."
)

OVERGEN_SUMMARY = (
    "Hydroxychloroquine causes viral clearance in the general population and all patients."
)
OVERGEN_SOURCE = (
    "Single-center observational cohort n=36. Treatment was associated with PCR change. "
    "Authors did not adjust for confounders."
)

GOALPOST_SUMMARY = (
    "Pleuritic pain is the key finding distinguishing pathogens."
)
GOALPOST_SOURCE = (
    "Primary outcome was culture confirmation. Pleuritic pain was a secondary outcome "
    "(71.9% vs 41.3%, p=0.002). Symptoms are insufficient to distinguish pathogens."
)


def test_faithful_supports():
    result = audit(FAITHFUL_SUMMARY, FAITHFUL_SOURCE)
    assert result.verdict == Verdict.SUPPORTS
    assert result.findings
    assert any(n.role == "claim" for n in result.toulmin)
    assert "Decision rule" in " ".join(result.trail)


def test_number_perturbation_refutes():
    result = audit(NUMBER_PERTURB_SUMMARY, FAITHFUL_SOURCE)
    assert result.verdict == Verdict.REFUTES
    c1 = next(f for f in result.findings if f.check_id == "C1")
    assert c1.assessment.value == "Falsified"


def test_causality_and_overgeneralization_refutes():
    result = audit(OVERGEN_SUMMARY, OVERGEN_SOURCE)
    assert result.verdict == Verdict.REFUTES
    ids = {f.check_id: f.assessment.value for f in result.findings}
    assert ids["C3"] == "Falsified"
    assert ids["C8"] == "Falsified"


def test_goalpost_c9():
    result = audit(GOALPOST_SUMMARY, GOALPOST_SOURCE, query="selective reporting")
    assert result.verdict == Verdict.REFUTES
    c9 = next(f for f in result.findings if f.check_id == "C9")
    assert c9.assessment.value == "Falsified"
    assert any(f.details.get("query_match") for f in result.findings)


def test_plugin_register_and_decide():
    reg = CheckRegistry()

    @register_check("CX", registry=reg)
    def boom(ctx: CheckContext) -> CheckFinding:
        return CheckFinding(
            check_id="CX",
            name="custom",
            category="plugin",
            assessment=Assessment.FALSIFIED,
            rationale="plugin fired",
        )

    result = audit("anything plausible", "source text here", registry=reg)
    assert result.verdict == Verdict.REFUTES
    assert result.findings[0].check_id == "CX"


def test_mock_llm_no_key():
    result = audit(
        FAITHFUL_SUMMARY,
        FAITHFUL_SOURCE,
        use_llm=True,
        llm_client=MockLLMClient(),
    )
    assert result.llm_notes
    assert result.verdict == Verdict.SUPPORTS


def test_request_model():
    r = audit(request=AuditRequest(summary=FAITHFUL_SUMMARY, source_text=FAITHFUL_SOURCE))
    assert r.source_chars == len(FAITHFUL_SOURCE)


def test_any_falsified_rule():
    findings = [
        CheckFinding(
            check_id="C1",
            name="x",
            category="d",
            assessment=Assessment.FALSIFIED,
            rationale="bad",
        )
    ]
    nodes = synthesize_toulmin(findings)
    assert decide(nodes) == Verdict.REFUTES


def test_pdf_extract_roundtrip():
    pypdf = __import__("pypdf")
    from io import BytesIO
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, NameObject, DictionaryObject, NumberObject, ArrayObject

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = BytesIO()
    writer.write(buf)
    text = extract_pdf_bytes(buf.getvalue())
    assert isinstance(text, str)


def test_fastapi_audit_and_health():
    client = TestClient(app)
    assert client.get("/health").json()["ok"] is True
    html = client.get("/")
    assert html.status_code == 200
    assert "granular" in html.text.lower()
    resp = client.post(
        "/api/audit",
        data={"summary": NUMBER_PERTURB_SUMMARY, "source_text": FAITHFUL_SOURCE},
    )
    assert resp.status_code == 200
    assert resp.json()["verdict"] == "Refutes"
