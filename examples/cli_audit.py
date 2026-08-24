"""Library usage without the web UI."""

from verirag import audit

if __name__ == "__main__":
    result = audit(
        summary="The drug causes cure in 99% of the general population (p=0.00001).",
        source_text="Observational cohort n=36, associated with 70.0% clearance, p=0.001. Single-center.",
        query="causality",
    )
    print(result.verdict.value)
    for line in result.trail:
        print("-", line)
