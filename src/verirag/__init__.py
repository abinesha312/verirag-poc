"""VeriRAG subset: post-retrieval methodological audit of study summaries.

Implements a deterministic subset of the Veritable taxonomy from
Mohole et al., arXiv:2507.17948 (https://arxiv.org/abs/2507.17948),
plus a plugin registry for extra audit checks and an optional LLM hook.
"""

from verirag.engine import audit
from verirag.models import (
    Assessment,
    AuditRequest,
    AuditResult,
    CheckFinding,
    ToulminNode,
    Verdict,
)
from verirag.plugins import CheckContext, CheckRegistry, register_check

__version__ = "0.1.0"

__all__ = [
    "Assessment",
    "AuditRequest",
    "AuditResult",
    "CheckContext",
    "CheckFinding",
    "CheckRegistry",
    "ToulminNode",
    "Verdict",
    "audit",
    "register_check",
    "__version__",
]
