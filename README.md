# verirag (interactive audit POC)

## Problem

Standard RAG treats retrieved scientific papers as equally valid evidence. VeriRAG
(Mohole et al.) argues this is *methodological blindness*: a fluent summary can
cite real numbers and still hide small samples, causality upgrades, goalpost
shifting, or number perturbations. The paper’s copilot output is a **verdict plus
a structured audit trail** (Veritable checks → Toulmin nodes → “any Falsified
⇒ Refutes”).

## What we built

An installable Python package (`verirag` 0.1.0) that runs a **deterministic subset**
of those checks on a claimed summary versus source text (or a PDF extract), plus
a **starter web app** for the paper’s stated interface gap.

Exact future-work sentence we implement:

> Finally, developing interactive interfaces for granular user queries remains a key priority.

The UI (and `audit(..., query=...)`) lets a gatekeeper paste a summary and source,
optionally ask a granular question (e.g. “C9 selective reporting”), and inspect
the verdict and trail. An optional OpenAI-compatible LLM hook can add notes;
**audits run with a mock client and no API key**.

This is a methodological subset, not a reproduction of the 1,730-summary
benchmark or the authors’ SLM two-agent stack.

## Citation

Mohole, S., Choi, H., Liu, S., Klymko, C., Kushwaha, S., Shi, D., Sakla, W.,
Galhotra, S., and Glatt, R. *VeriRAG: A Post-Retrieval Auditing of Scientific
Study Summaries*. arXiv:2507.17948.  
https://arxiv.org/abs/2507.17948

## Install

```bash
cd /workspace/pocs/verirag
python -m pip install -e ".[dev]"
```

## Library

```python
from verirag import audit, register_check, CheckFinding, Assessment, CheckContext

result = audit(summary="...", source_text="...", query="sample size")
print(result.verdict, result.trail)

@register_check("C99")
def extra(ctx: CheckContext) -> CheckFinding:
    return CheckFinding(
        check_id="C99", name="custom", category="plugin",
        assessment=Assessment.STRONG, rationale="example plugin",
    )
```

Built-in checks (plugin-registered on import): C1 data integrity, C2 missing data,
C3 representativeness, C6 sample size, C8 confounding/causality, C9 source
consistency / selective reporting, C11 post-hoc subgroup.

Optional LLM: set `use_llm=True`. If `OPENAI_API_KEY` / `VERIRAG_OPENAI_API_KEY`
is unset, a mock client is used.

## Web starter

```bash
python -m verirag_app --host 127.0.0.1 --port 8765
```

Open http://127.0.0.1:8765 — paste summary + text or upload a PDF.

## Tests

```bash
python -m pytest -q
```

No API keys required.

## License

MIT. See `LICENSE`.
