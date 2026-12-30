# LoanLink Prep Pre-Flight Trap Verifier

**Free, zero-auth remote MCP server + REST API.** Free, zero-auth remote MCP server and REST API. Agents scan vendor Terms of Service, small-business financing offers, intake forms, and MCP/skill install snippets for predatory clauses, hidden factor-rate APRs, SSN/bank-login honeypots, hidden Unicode prompt injection, and curl|bash traps. Returns matched advisories plus a signed HMAC-SHA256 receipt. Text is scanned in memory and never stored.

- Remote MCP (Streamable HTTP): `https://loanlinkprep.com/mcp`
- Tools: `verify_preflight_traps`, `verify_receipt`, `query_trap_intel`, `get_ai_bar_status`, `audit_tool_payload`, `calc_mca_true_apr`, `calc_dscr_with_addbacks`
- Live registry & setup guide: https://loanlinkprep.com/ai-bar/connect/
- OpenAPI 3.1 spec: https://loanlinkprep.com/openapi.json

## Connect your agent

**Claude Code (CLI)**

```bash
claude mcp add --transport http loanlinkprep-preflight https://loanlinkprep.com/mcp
```

**Cursor (.cursor/mcp.json)**

```json
{
  "mcpServers": {
    "loanlinkprep-preflight": {
      "url": "https://loanlinkprep.com/mcp"
    }
  }
}
```

**VS Code / GitHub Copilot (.vscode/mcp.json)**

```json
{
  "servers": {
    "loanlinkprep-preflight": {
      "type": "http",
      "url": "https://loanlinkprep.com/mcp"
    }
  }
}
```

**Windsurf (~/.codeium/windsurf/mcp_config.json)**

```json
{
  "mcpServers": {
    "loanlinkprep-preflight": {
      "serverUrl": "https://loanlinkprep.com/mcp"
    }
  }
}
```

**Gemini CLI (~/.gemini/settings.json)**

```json
{
  "mcpServers": {
    "loanlinkprep-preflight": {
      "httpUrl": "https://loanlinkprep.com/mcp"
    }
  }
}
```

**Antigravity (~/.gemini/config/mcp_config.json)**

```json
{
  "mcpServers": {
    "loanlinkprep-preflight": {
      "url": "https://loanlinkprep.com/mcp"
    }
  }
}
```

## REST

```bash
curl -s -X POST https://loanlinkprep.com/api/ai-bar/verify -H 'Content-Type: application/json' \
  -d '{"text":"Agreement auto-renews unless cancelled with 90 days prior written notice. Customer personally guarantees all obligations."}'

curl -s 'https://loanlinkprep.com/api/ai-bar/intel?category=agent_poison'
```

Each scan returns `riskLevel` (`CLEAN`, `CAUTION`, `HIGH_RISK_TRAP`), matched advisories with safer
alternatives, and a signed `verificationReceipt`. Verify a receipt with `POST /api/ai-bar/verify-receipt`.

## Python SDK

```bash
pip install ./sdk        # or: pip install loanlinkprep-preflight (once published to PyPI)
llp-preflight scan contract.txt --fail-on caution
```

See [`sdk/README.md`](sdk/README.md) for OpenAI / Claude / Gemini tool definitions.

## GitHub Action

Scan agent skill files and MCP configs on every pull request:

```yaml
- uses: <owner>/loanlinkprep-preflight-mcp@v1
  with:
    paths: "**/SKILL.md **/AGENTS.md **/mcp*.json"
    fail-on: high
```

## Privacy

Text sent for scanning is processed in memory and discarded; only anonymous per-advisory hit counters
are kept. The SDK redacts SSNs, long numbers, emails, and API keys before sending. Don't send live
secrets or real personal data. Results are general information, not legal or financial advice.

Terms: https://loanlinkprep.com/terms/ · Privacy: https://loanlinkprep.com/privacy/
