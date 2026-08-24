from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from verirag.models import CheckFinding


@dataclass
class CheckContext:
    summary: str
    source_text: str
    query: str = ""
    summary_lower: str = field(init=False)
    source_lower: str = field(init=False)

    def __post_init__(self) -> None:
        self.summary_lower = self.summary.lower()
        self.source_lower = self.source_text.lower()


CheckFn = Callable[[CheckContext], CheckFinding]


class CheckRegistry:
    def __init__(self) -> None:
        self._checks: dict[str, CheckFn] = {}
        self._order: list[str] = []

    def register(self, check_id: str, fn: CheckFn | None = None):
        def decorator(func: CheckFn) -> CheckFn:
            if check_id in self._checks:
                raise ValueError(f"check already registered: {check_id}")
            self._checks[check_id] = func
            self._order.append(check_id)
            return func

        if fn is not None:
            return decorator(fn)
        return decorator

    def unregister(self, check_id: str) -> None:
        self._checks.pop(check_id, None)
        if check_id in self._order:
            self._order.remove(check_id)

    def run_all(self, ctx: CheckContext) -> list[CheckFinding]:
        findings = []
        for check_id in self._order:
            findings.append(self._checks[check_id](ctx))
        return findings

    def ids(self) -> list[str]:
        return list(self._order)


default_registry = CheckRegistry()


def register_check(check_id: str, registry: CheckRegistry | None = None):
    """Decorator to register a custom Veritable-style audit check."""
    target = registry or default_registry
    return target.register(check_id)
