"""LoanLink Prep Pre-Flight Trap Verifier client.

Zero-dependency client for the free, zero-auth verification API and remote MCP server:
scan vendor terms, financing offers, intake forms, and MCP/skill install snippets for predatory
clauses, data honeypots, and prompt-injection traps, and verify signed receipts.
"""
from .client import DEFAULT_API_BASE, PreflightClient, PreflightError, scrub_pii
from .tools import (
    TOOL_SPECS,
    anthropic_tools,
    gemini_function_declarations,
    handle_tool_call,
    openai_chat_tools,
    openai_responses_tools,
)

__version__ = "0.1.0"
__all__ = [
    "DEFAULT_API_BASE",
    "PreflightClient",
    "PreflightError",
    "scrub_pii",
    "TOOL_SPECS",
    "anthropic_tools",
    "gemini_function_declarations",
    "handle_tool_call",
    "openai_chat_tools",
    "openai_responses_tools",
    "__version__",
]
