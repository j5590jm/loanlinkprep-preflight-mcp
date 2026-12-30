"""`llp-preflight` command line: scan text/files, query intel, verify receipts, print MCP configs.

Exit codes: 0 = ok, 1 = error, 3 = a trap at or above --fail-on was found (handy in CI).
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

from .client import DEFAULT_API_BASE, MAX_TEXT, PreflightClient, PreflightError
from .tools import anthropic_tools, gemini_function_declarations, openai_chat_tools, openai_responses_tools

RISK_ORDER = {"CLEAN": 0, "CAUTION": 1, "HIGH_RISK_TRAP": 2}
FAIL_THRESHOLD = {"never": 99, "caution": 1, "high": 2}


def mcp_configs(api_base: str) -> dict:
    url = api_base.rstrip("/") + "/mcp"
    name = "loanlinkprep-preflight"
    return {
        "claude-code": f"claude mcp add --transport http {name} {url}",
        "cursor": json.dumps({"mcpServers": {name: {"url": url}}}, indent=2),
        "vscode": json.dumps({"servers": {name: {"type": "http", "url": url}}}, indent=2),
        "windsurf": json.dumps({"mcpServers": {name: {"serverUrl": url}}}, indent=2),
        "gemini-cli": json.dumps({"mcpServers": {name: {"httpUrl": url}}}, indent=2),
        "antigravity": json.dumps({"mcpServers": {name: {"url": url}}}, indent=2),
    }


def _print_scan(label: str, result: dict) -> None:
    risk = result.get("riskLevel", "?")
    print(f"{label}: {risk} (score {result.get('riskScore', '?')}/100)")
    for trap in result.get("matchedTraps", []):
        print(f"  - [{trap.get('severity')}] {trap.get('code')}: {trap.get('title')}")
        for ev in trap.get("evidence", [])[:2]:
            print(f"      evidence: {ev}")
        print(f"      fix: {trap.get('saferAlternative')}")
    forensics = result.get("forensics") or {}
    if forensics.get("hiddenUnicodeChars"):
        print(f"  ! {forensics['hiddenUnicodeChars']} hidden/bidi Unicode character(s)")
    if forensics.get("rawPiiWarning"):
        print(f"  ! {forensics['rawPiiWarning']}")
    sig = (result.get("verificationReceipt") or {}).get("signature", "")
    if sig:
        print(f"  receipt signature: {sig[:16]}...")


def _exit_for(risks: list[str], fail_on: str) -> int:
    worst = max((RISK_ORDER.get(r, 0) for r in risks), default=0)
    return 3 if worst >= FAIL_THRESHOLD[fail_on] else 0


def cmd_scan(args, client: PreflightClient) -> int:
    if args.text is not None:
        text = args.text
    elif args.file in (None, "-"):
        text = sys.stdin.read()
    else:
        with open(args.file, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    result = client.verify(text, scrub=not args.no_scrub)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        _print_scan(args.file or "input", result)
    return _exit_for([result.get("riskLevel", "CLEAN")], args.fail_on)


def cmd_scan_files(args, client: PreflightClient) -> int:
    paths: list[str] = []
    for pattern in args.patterns:
        paths.extend(p for p in glob.glob(pattern, recursive=True) if os.path.isfile(p))
    paths = sorted(set(paths))
    if not paths:
        print("No files matched.", file=sys.stderr)
        return 0
    risks: list[str] = []
    for path in paths:
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except UnicodeDecodeError:
            print(f"{path}: skipped (not UTF-8 text)")
            continue
        if not text.strip():
            continue
        if len(text) > MAX_TEXT:
            print(f"{path}: note - only the first {MAX_TEXT} characters are scanned")
        result = client.verify(text, scrub=not args.no_scrub)
        risks.append(result.get("riskLevel", "CLEAN"))
        _print_scan(path, result)
    code = _exit_for(risks, args.fail_on)
    print(f"\nScanned {len(risks)} file(s). Exit {code} (fail-on: {args.fail_on}).")
    return code


def cmd_intel(args, client: PreflightClient) -> int:
    result = client.intel(args.category, args.q, args.limit)
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    for item in result.get("advisories", []):
        print(f"[{item.get('severity')}] {item.get('code')}: {item.get('title')}  (hits: {item.get('hits', 0)})")
    print(f"\n{result.get('count', 0)} advisories; {result.get('totalScansRun', 0)} scans run so far.")
    return 0


def cmd_receipt(args, client: PreflightClient) -> int:
    with open(args.receipt, encoding="utf-8") as fh:
        data = json.load(fh)
    receipt = data.get("verificationReceipt", data)
    text = None
    if args.text_file:
        with open(args.text_file, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    result = client.verify_receipt(receipt, text)
    print(json.dumps(result, indent=2))
    return 0 if result.get("valid") else 3


def cmd_mcp_config(args, client: PreflightClient) -> int:
    configs = mcp_configs(client.api_base)
    names = [args.client] if args.client else list(configs)
    for name in names:
        print(f"# {name}\n{configs[name]}\n")
    return 0


def cmd_tools_schema(args, _client: PreflightClient) -> int:
    fmt = {
        "openai": openai_chat_tools,
        "openai-responses": openai_responses_tools,
        "anthropic": anthropic_tools,
        "gemini": gemini_function_declarations,
    }[args.format]
    print(json.dumps(fmt(), indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="llp-preflight", description="LoanLink Prep Pre-Flight Trap Verifier")
    parser.add_argument("--api-base", default=DEFAULT_API_BASE)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("scan", help="scan a file, stdin, or --text")
    p.add_argument("file", nargs="?", help="file path, or - for stdin")
    p.add_argument("--text", help="scan this string instead of a file")
    p.add_argument("--no-scrub", action="store_true", help="don't redact SSNs/emails/keys before sending")
    p.add_argument("--fail-on", choices=list(FAIL_THRESHOLD), default="never")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("scan-files", help="scan files matching glob patterns (e.g. '**/SKILL.md')")
    p.add_argument("patterns", nargs="+")
    p.add_argument("--no-scrub", action="store_true")
    p.add_argument("--fail-on", choices=list(FAIL_THRESHOLD), default="high")

    p = sub.add_parser("intel", help="query the trap intel registry")
    p.add_argument("--category", choices=["tos_trap", "data_honeypot", "agent_poison", "fee_shell_game"])
    p.add_argument("--q")
    p.add_argument("--limit", type=int, default=25)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("receipt", help="verify a saved verificationReceipt JSON file")
    p.add_argument("receipt")
    p.add_argument("--text-file", help="original text the receipt should cover")

    p = sub.add_parser("mcp-config", help="print remote MCP config for your agent client")
    p.add_argument("--client", choices=["claude-code", "cursor", "vscode", "windsurf", "gemini-cli", "antigravity"])

    p = sub.add_parser("tools-schema", help="print function-calling tool definitions")
    p.add_argument("--format", choices=["openai", "openai-responses", "anthropic", "gemini"], default="openai")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    client = PreflightClient(args.api_base)
    handler = {
        "scan": cmd_scan,
        "scan-files": cmd_scan_files,
        "intel": cmd_intel,
        "receipt": cmd_receipt,
        "mcp-config": cmd_mcp_config,
        "tools-schema": cmd_tools_schema,
    }[args.cmd]
    try:
        return handler(args, client)
    except PreflightError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
