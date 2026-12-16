"""Execution-configuration fingerprint for paper authorization scopes.

The autonomy package deliberately does not import financial engines.  The
execution fingerprint is therefore computed here and passed into the scope as
a plain value; changing an execution default still invalidates old grants.
"""

from __future__ import annotations

from novacontrol.novamarket.autonomy.authorization import fingerprint
from novacontrol.novamarket.execution.config import ExecutionConfig


def execution_scope_fingerprint() -> str:
    """Fingerprint the execution configuration that a grant authorizes."""

    execution = ExecutionConfig()
    return fingerprint(
        {
            "version": execution.version,
            "require_fresh_data": execution.require_fresh_data,
            "stale_after_seconds": execution.stale_after_seconds,
            "allow_bar_fallback": execution.allow_bar_fallback,
            "participation_rate": str(execution.participation_rate),
        }
    )
