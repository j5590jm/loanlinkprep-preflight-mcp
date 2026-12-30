"""HTTP client for the LoanLink Prep verification API (stdlib only)."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_API_BASE = os.environ.get("LLP_API_BASE", "https://loanlinkprep.com").rstrip("/")
# Cloudflare rejects Python's default "Python-urllib/3.x" agent, so the client always identifies itself.
USER_AGENT = "loanlinkprep-preflight/0.1.0 (+https://loanlinkprep.com/ai-bar/)"
MAX_TEXT = 12_000

_SCRUBBERS = [
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED-SSN]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED-AWS-KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"), "[REDACTED-GITHUB-TOKEN]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "[REDACTED-GOOGLE-KEY]"),
    (re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}\b"), "[REDACTED-API-KEY]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED-EMAIL]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[REDACTED-NUMBER]"),
]


def scrub_pii(text: str) -> str:
    """Redact SSNs, card/account-length numbers, emails, and common API key formats before sending."""
    for pattern, replacement in _SCRUBBERS:
        text = pattern.sub(replacement, text)
    return text


class PreflightError(Exception):
    def __init__(self, status: int, message: str, payload: Any = None):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status
        self.payload = payload


class PreflightClient:
    """Client for /api/ai-bar/verify, /verify-receipt, /intel, /rules, and the /mcp server."""

    def __init__(
        self,
        api_base: str = DEFAULT_API_BASE,
        *,
        timeout: float = 20.0,
        retries_on_429: int = 1,
        retry_wait: float = 61.0,
        user_agent: str = USER_AGENT,
    ) -> None:
        self.api_base = api_base.rstrip("/")
        self.timeout = timeout
        self.retries_on_429 = retries_on_429
        self.retry_wait = retry_wait
        self.user_agent = user_agent

    # ------------------------------------------------------------------ transport
    def _request(self, method: str, path: str, body: Any = None, *, ok_statuses=(200,)) -> Any:
        url = self.api_base + path
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"User-Agent": self.user_agent, "Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        attempt = 0
        while True:
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read()
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as exc:
                raw = exc.read() if exc.fp else b""
                try:
                    payload = json.loads(raw) if raw else {}
                except ValueError:
                    payload = {"error": raw.decode("utf-8", "replace")[:300]}
                if exc.code in ok_statuses:
                    return payload
                if exc.code == 429 and attempt < self.retries_on_429:
                    attempt += 1
                    time.sleep(self.retry_wait)
                    continue
                message = payload.get("error") if isinstance(payload, dict) else None
                raise PreflightError(exc.code, message or exc.reason or "request failed", payload) from None
            except urllib.error.URLError as exc:
                raise PreflightError(0, f"network error: {exc.reason}") from None

    # ------------------------------------------------------------------ REST API
    def verify(self, text: str, *, scrub: bool = True) -> dict:
        """Zero-retention pre-flight scan. Returns riskLevel, matchedTraps, and a signed verificationReceipt.

        With scrub=True (default) SSNs, long numbers, emails, and API keys are redacted first; the receipt
        then covers the scrubbed text, which is returned in result["_client"]["submittedText"].
        """
        if not isinstance(text, str) or not text.strip():
            raise ValueError("text must be a non-empty string")
        sent = scrub_pii(text) if scrub else text
        result = self._request("POST", "/api/ai-bar/verify", {"text": sent[:MAX_TEXT]})
        result["_client"] = {
            "scrubbed": sent != text,
            "truncated": len(sent) > MAX_TEXT,
            "submittedText": sent[:MAX_TEXT],
        }
        return result

    def verify_receipt(self, receipt: dict, text: str | None = None) -> dict:
        """Check a receipt's HMAC signature (and that it covers `text`, if given). Never raises for invalid receipts."""
        body: dict = {"verificationReceipt": receipt}
        if text is not None:
            body["text"] = text[:MAX_TEXT]
        return self._request("POST", "/api/ai-bar/verify-receipt", body, ok_statuses=(200, 400))

    def intel(self, category: str | None = None, q: str | None = None, limit: int = 25) -> dict:
        """Query the Trap & Business-BS Intel Registry."""
        params = {"limit": str(limit)}
        if category:
            params["category"] = category
        if q:
            params["q"] = q
        return self._request("GET", "/api/ai-bar/intel?" + urllib.parse.urlencode(params))

    def rules(self) -> dict:
        return self._request("GET", "/api/ai-bar/rules")

    # ------------------------------------------------------------------ MCP
    def mcp(self, method: str, params: dict | None = None, request_id: int = 1) -> dict:
        """Raw JSON-RPC call to the remote MCP server."""
        body: dict = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            body["params"] = params
        return self._request("POST", "/mcp", body)

    def call_tool(self, name: str, arguments: dict | None = None) -> Any:
        """Call an MCP tool and return its decoded JSON result."""
        res = self.mcp("tools/call", {"name": name, "arguments": arguments or {}})
        if "error" in res:
            raise PreflightError(200, res["error"].get("message", "MCP error"), res)
        content = (res.get("result") or {}).get("content") or [{}]
        text = content[0].get("text", "")
        try:
            return json.loads(text)
        except ValueError:
            return text
