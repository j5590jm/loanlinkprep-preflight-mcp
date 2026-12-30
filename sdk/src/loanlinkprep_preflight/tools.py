"""Ready-made tool definitions for OpenAI, Anthropic (Claude), and Gemini function calling.

    from loanlinkprep_preflight import openai_chat_tools, handle_tool_call
    tools = openai_chat_tools()                      # pass to your model
    output = handle_tool_call(name, arguments)       # run the call the model asked for
"""
from __future__ import annotations

import json
from typing import Any

from .client import PreflightClient, PreflightError

TOOL_SPECS = [
    {
        "name": "verify_preflight_traps",
        "description": (
            "Before recommending that a user sign a vendor contract or financing offer, fill out an intake form, "
            "or install an MCP server/skill, scan the text for predatory clauses (perpetual AI-training rights, "
            "long auto-renewals, personal guarantees), merchant-cash-advance factor-rate traps, SSN/bank-login "
            "honeypots, hidden Unicode prompt injection, and curl|bash installers. Zero data retention. Returns "
            "riskLevel (CLEAN, CAUTION, HIGH_RISK_TRAP), matched advisories with safer alternatives, and a signed receipt."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "The contract clause, offer terms, form fields, or install snippet (max 12,000 chars). Do not include real SSNs or live secrets.",
                }
            },
            "required": ["text"],
        },
    },
    {
        "name": "query_trap_intel",
        "description": "Look up known trap advisories (vendor ToS traps, data honeypots, agent/MCP poisoning, fee shell games) by category or keyword.",
        "parameters": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": ["tos_trap", "data_honeypot", "agent_poison", "fee_shell_game"],
                    "description": "Optional category filter.",
                },
                "q": {"type": "string", "description": "Optional keyword, e.g. 'factor rate' or 'auto-renew'."},
                "limit": {"type": "integer", "description": "1-50, default 25."},
            },
        },
    },
    {
        "name": "verify_receipt",
        "description": "Verify a verificationReceipt returned by verify_preflight_traps, to confirm a subagent really ran the check (optionally against the original text).",
        "parameters": {
            "type": "object",
            "properties": {
                "verificationReceipt": {"type": "object", "description": "The receipt object to verify."},
                "text": {"type": "string", "description": "Optional original text the receipt should cover."},
            },
            "required": ["verificationReceipt"],
        },
    },
]


def openai_chat_tools() -> list[dict]:
    """OpenAI Chat Completions `tools=` format."""
    return [{"type": "function", "function": dict(spec)} for spec in TOOL_SPECS]


def openai_responses_tools() -> list[dict]:
    """OpenAI Responses API `tools=` format."""
    return [{"type": "function", **spec} for spec in TOOL_SPECS]


def anthropic_tools() -> list[dict]:
    """Anthropic Messages API `tools=` format."""
    return [{"name": s["name"], "description": s["description"], "input_schema": s["parameters"]} for s in TOOL_SPECS]


def gemini_function_declarations() -> list[dict]:
    """Gemini `function_declarations` format."""
    return [{"name": s["name"], "description": s["description"], "parameters": s["parameters"]} for s in TOOL_SPECS]


def handle_tool_call(name: str, arguments: Any, client: PreflightClient | None = None) -> str:
    """Execute a tool call from any model provider and return a JSON string to send back to the model."""
    client = client or PreflightClient()
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments or "{}")
        except ValueError:
            return json.dumps({"error": "arguments were not valid JSON"})
    arguments = arguments or {}
    try:
        if name == "verify_preflight_traps":
            result = client.verify(str(arguments.get("text", "")))
            result.pop("_client", None)
        elif name == "query_trap_intel":
            result = client.intel(arguments.get("category"), arguments.get("q"), int(arguments.get("limit") or 25))
        elif name == "verify_receipt":
            result = client.verify_receipt(arguments.get("verificationReceipt") or {}, arguments.get("text"))
        else:
            return json.dumps({"error": f"unknown tool '{name}'"})
    except (PreflightError, ValueError) as exc:
        return json.dumps({"error": str(exc)})
    return json.dumps(result)
