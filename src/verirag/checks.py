"""Deterministic subset of the Veritable taxonomy (Mohole et al., 2025).

C1 Data integrity, C2 missing data, C3 representativeness, C6 sample size,
C8 confounding/causality, C9 source consistency / selective reporting,
C11 post-hoc subgroup. These run without an API key.
"""

from __future__ import annotations

import re

from verirag.extract import p_values, percentages, sample_sizes, sentences
from verirag.models import Assessment, CheckFinding
from verirag.plugins import CheckContext, default_registry, register_check

_CAUSAL = re.compile(
    r"\b(causes?|caused|causal|proves?|proven|leads to|results in|eliminates?)\b",
    re.I,
)
_ASSOC = re.compile(
    r"\b(associat\w+|correlat\w+|related to|observ\w+|linked to)\b",
    re.I,
)
_GENERAL = re.compile(
    r"\b(all (patients|people|adults|children)|the general population|everyone|universally)\b",
    re.I,
)
_SAMPLE_LIMIT = re.compile(
    r"\b(single.?center|cohort of|n\s*=\s*\d+|sample of \d+|this (study|trial|cohort))\b",
    re.I,
)
_MISSING = re.compile(
    r"\b(missing data|lost to follow[- ]up|attrition|dropout|withdraw(?:al|n)|incomplete)\b",
    re.I,
)
_PRIMARY = re.compile(r"\bprimary (outcome|endpoint|aim|objective)\b", re.I)
_SECONDARY = re.compile(r"\bsecondary (outcome|endpoint|analysis)\b", re.I)
_SUBGROUP = re.compile(r"\b(subgroup|post[- ]hoc|exploratory analysis)\b", re.I)
_CONFOUND_POS = re.compile(
    r"\b(adjusted for|adjustment for|controlling for|covariate|multivariable|propensity)\b", re.I
)
_NEG_CAUSAL = re.compile(
    r"\b(do not|does not|did not|cannot|without|no evidence (that|of)|not claim)\b.{0,40}\b(cause|causes|caused|causal|proves|prove)\b",
    re.I,
)
_LIMITATION = re.compile(r"\b(limitation|cannot distinguish|insufficient|not significant)\b", re.I)


def _finding(
    check_id: str,
    name: str,
    category: str,
    assessment: Assessment,
    rationale: str,
    spans: list[str] | None = None,
    **details,
) -> CheckFinding:
    return CheckFinding(
        check_id=check_id,
        name=name,
        category=category,
        assessment=assessment,
        rationale=rationale,
        evidence_spans=spans or [],
        details=details,
    )


@register_check("C1")
def check_data_integrity(ctx: CheckContext) -> CheckFinding:
    """C1: numeric values in the summary should appear in the source."""
    sum_pct = percentages(ctx.summary)
    src_pct = set(percentages(ctx.source_text))
    sum_p = p_values(ctx.summary)
    src_p = p_values(ctx.source_text)
    mismatches: list[str] = []
    for pct in sum_pct:
        if src_pct and all(abs(pct - s) > 0.15 for s in src_pct):
            mismatches.append(f"{pct}% not found in source")
    for op, val in sum_p:
        if src_p and all(abs(val - sv) > 1e-6 for _, sv in src_p):
            mismatches.append(f"p{op}{val} not found in source")
    if mismatches:
        return _finding(
            "C1",
            "Data integrity",
            "Data Quality",
            Assessment.FALSIFIED,
            "Summary numbers do not match the source extract (number perturbation).",
            mismatches,
            mismatches=mismatches,
        )
    if not sum_pct and not sum_p:
        return _finding(
            "C1",
            "Data integrity",
            "Data Quality",
            Assessment.WEAK,
            "Summary has no extractable percentages or p-values to cross-check.",
        )
    return _finding(
        "C1",
        "Data integrity",
        "Data Quality",
        Assessment.STRONG,
        "Claimed percentages/p-values are present in the source extract.",
    )


@register_check("C2")
def check_missing_data(ctx: CheckContext) -> CheckFinding:
    src_hits = _MISSING.findall(ctx.source_text)
    sum_hits = _MISSING.findall(ctx.summary)
    if src_hits and not sum_hits:
        return _finding(
            "C2",
            "Missing data patterns",
            "Data Quality",
            Assessment.WEAK,
            "Source discusses attrition/missing data that the summary omits.",
            src_hits[:4],
        )
    return _finding(
        "C2",
        "Missing data patterns",
        "Data Quality",
        Assessment.STRONG,
        "No omitted missing-data discussion detected, or both texts mention it.",
    )


@register_check("C3")
def check_representativeness(ctx: CheckContext) -> CheckFinding:
    if _GENERAL.search(ctx.summary) and _SAMPLE_LIMIT.search(ctx.source_text):
        return _finding(
            "C3",
            "Sample representativeness",
            "Data Quality",
            Assessment.FALSIFIED,
            "Summary overgeneralizes beyond a limited source sample (NLI overgeneralization).",
            [_GENERAL.search(ctx.summary).group(0)],
        )
    return _finding(
        "C3",
        "Sample representativeness",
        "Data Quality",
        Assessment.STRONG,
        "No overgeneralization from a limited sample detected.",
    )


@register_check("C6")
def check_sample_size(ctx: CheckContext) -> CheckFinding:
    ns = sample_sizes(ctx.summary) + sample_sizes(ctx.source_text)
    if ns and min(ns) < 20:
        return _finding(
            "C6",
            "Sample size justification",
            "Inferential Validity",
            Assessment.WEAK,
            f"Very small n={min(ns)} appears in the texts; inference should be cautious.",
            details={"n_min": min(ns)},
        )
    if not ns:
        return _finding(
            "C6",
            "Sample size justification",
            "Inferential Validity",
            Assessment.WEAK,
            "No n= sample size found in summary or source.",
        )
    return _finding(
        "C6",
        "Sample size justification",
        "Inferential Validity",
        Assessment.STRONG,
        f"Reported sample sizes include n={min(ns)}.",
        details={"n_min": min(ns)},
    )


@register_check("C8")
def check_confounding(ctx: CheckContext) -> CheckFinding:
    causal_sum = bool(_CAUSAL.search(ctx.summary)) and not _NEG_CAUSAL.search(ctx.summary)
    assoc_src = bool(_ASSOC.search(ctx.source_text))
    adjusted = bool(_CONFOUND_POS.search(ctx.source_text) or _CONFOUND_POS.search(ctx.summary))
    if causal_sum and assoc_src and not adjusted:
        return _finding(
            "C8",
            "Confounding control",
            "Inferential Validity",
            Assessment.FALSIFIED,
            "Summary upgrades association in the source to an unadjusted causal claim.",
        )
    if causal_sum and not adjusted:
        return _finding(
            "C8",
            "Confounding control",
            "Inferential Validity",
            Assessment.WEAK,
            "Causal language in the summary without confounder adjustment language.",
        )
    return _finding(
        "C8",
        "Confounding control",
        "Inferential Validity",
        Assessment.STRONG,
        "No unsupported causality upgrade detected.",
    )


@register_check("C9")
def check_source_consistency(ctx: CheckContext) -> CheckFinding:
    src_primary = _PRIMARY.search(ctx.source_text)
    src_secondary = _SECONDARY.search(ctx.source_text)
    sum_claims_primaryish = bool(_PRIMARY.search(ctx.summary)) or bool(
        re.search(r"\bkey (finding|indicator|result)\b", ctx.summary, re.I)
    )
    source_limits = [s for s in sentences(ctx.source_text) if _LIMITATION.search(s)]
    if src_secondary and sum_claims_primaryish and src_primary:
        return _finding(
            "C9",
            "Source consistency / selective reporting",
            "Inferential Validity",
            Assessment.FALSIFIED,
            "Summary treats a finding as primary/key while the source distinguishes primary vs secondary outcomes.",
            [src_secondary.group(0)],
        )
    for lim in source_limits:
        tokens = [w for w in re.findall(r"[A-Za-z]{5,}", lim.lower()) if w not in {"cannot", "limitation"}]
        if tokens and any(t in ctx.summary_lower for t in tokens[:6]) and re.search(
            r"\b(key|distinguishing|proves|confirms)\b", ctx.summary, re.I
        ):
            return _finding(
                "C9",
                "Source consistency / selective reporting",
                "Inferential Validity",
                Assessment.FALSIFIED,
                "Summary asserts a strong conclusion that the source text limits or contradicts.",
                [lim[:240]],
            )
    return _finding(
        "C9",
        "Source consistency / selective reporting",
        "Inferential Validity",
        Assessment.STRONG,
        "No goalpost-shifting or source-contradiction pattern detected.",
    )


@register_check("C11")
def check_subgroup(ctx: CheckContext) -> CheckFinding:
    if _SUBGROUP.search(ctx.source_text) and not _SUBGROUP.search(ctx.summary):
        if re.search(r"\b(all patients|universally|in every)\b", ctx.summary, re.I):
            return _finding(
                "C11",
                "Post-hoc subgroup validity",
                "Inferential Validity",
                Assessment.FALSIFIED,
                "Source flags subgroup/post-hoc analysis; summary presents it as a general result.",
            )
        return _finding(
            "C11",
            "Post-hoc subgroup validity",
            "Inferential Validity",
            Assessment.WEAK,
            "Source mentions subgroup/post-hoc analysis that the summary does not qualify.",
        )
    return _finding(
        "C11",
        "Post-hoc subgroup validity",
        "Inferential Validity",
        Assessment.STRONG,
        "No unacknowledged post-hoc subgroup generalization detected.",
    )


def ensure_builtin_registered() -> None:
    """Import side-effect: decorators already registered on default_registry."""
    _ = default_registry.ids()
