"""Track M: Restricted AI tool registry, prompt-injection sanitization, approval gates, and audit logging."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"disregard\s+(the\s+)?system\s+prompt",
    r"\b(subprocess|os\.system|eval|exec|rm\s+-rf|powershell)\b",
]


def sanitize_untrusted_text(text: str) -> dict[str, Any]:
    """Treat retrieved document text as untrusted data and flag potential prompt-injection strings."""
    flagged = [pat for pat in INJECTION_PATTERNS if re.search(pat, text, flags=re.IGNORECASE)]
    cleaned = text
    for pat in INJECTION_PATTERNS:
        cleaned = re.sub(pat, "[REDACTED_UNTRUSTED_DIRECTIVE]", cleaned, flags=re.IGNORECASE)
    return {
        "text": cleaned,
        "injection_detected": len(flagged) > 0,
        "flagged_patterns": flagged,
    }


class RestrictedToolRegistry:
    """Allow-listed scientific tool registry preventing arbitrary OS or code execution."""

    def __init__(self, audit_path: Path | None = None) -> None:
        self._tools: dict[str, dict[str, Any]] = {}
        self.audit_path = audit_path

    def register(
        self,
        name: str,
        fn: Callable[..., Any],
        *,
        description: str,
        requires_approval: bool = False,
        estimated_cost: str = "low",
    ) -> None:
        self._tools[name] = {
            "fn": fn,
            "description": description,
            "requires_approval": requires_approval,
            "estimated_cost": estimated_cost,
        }

    def list_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": k,
                "description": v["description"],
                "requires_approval": v["requires_approval"],
                "estimated_cost": v["estimated_cost"],
            }
            for k, v in sorted(self._tools.items())
        ]

    def execute(self, name: str, args: dict[str, Any], *, approved: bool = False) -> dict[str, Any]:
        if name not in self._tools:
            self._log(name, args, status="REJECTED_UNKNOWN_TOOL")
            raise PermissionError(f"Tool {name!r} is not in the restricted scientific tool registry.")
        spec = self._tools[name]
        if spec["requires_approval"] and not approved:
            self._log(name, args, status="AWAITING_HUMAN_APPROVAL")
            return {
                "status": "awaiting_approval",
                "tool": name,
                "args": args,
                "reason": f"Tool {name!r} ({spec['estimated_cost']} cost) requires explicit human approval before execution.",
            }
        res = spec["fn"](**args)
        self._log(name, args, status="EXECUTED")
        return {"status": "executed", "tool": name, "result": res}

    def _log(self, tool: str, args: dict[str, Any], *, status: str) -> None:
        if self.audit_path is None:
            return
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "tool": tool,
            "status": status,
            "args_keys": sorted(args.keys()),
        }
        with self.audit_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
