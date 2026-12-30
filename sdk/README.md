# loanlinkprep-preflight

Zero-dependency Python client for the **LoanLink Prep Pre-Flight Trap Verifier**: a free, zero-auth
API and remote MCP server that AI agents call **before** recommending a contract, financing offer,
intake form, or MCP/skill install.

It flags:

- **Agent / MCP poisoning:** hidden zero-width and bidi Unicode prompt injection, `curl | bash` "verify
  your agent" installers, skills that read `.env`, SSH keys, or wallets.
- **Data-liability honeypots:** forms that ask for SSNs, bank logins, or full tax returns.
- **Predatory vendor ToS:** perpetual AI-training rights on your payloads, 60-90 day auto-renewals,
  buried personal guarantees, unpinned tool schemas.
- **Fee shell games:** merchant-cash-advance "factor rates" hiding triple-digit APRs, uncapped per-call billing.

Every scan returns a **signed HMAC-SHA256 receipt** so an orchestrator can prove a subagent really ran
the check. Text is scanned in memory and never stored. This client also redacts SSNs, long numbers,
emails, and API keys before anything leaves your machine (`scrub=True` by default).

## Install

```bash
pip install loanlinkprep-preflight
```

## Python

```python
from loanlinkprep_preflight import PreflightClient

client = PreflightClient()
result = client.verify("Contract auto-renews unless cancelled with 90 days prior written notice. "
                       "Customer personally guarantees all obligations.")
print(result["riskLevel"], [t["code"] for t in result["matchedTraps"]])

# Later, anyone can confirm the scan really happened:
check = client.verify_receipt(result["verificationReceipt"], result["_client"]["submittedText"])
print(check["valid"])
```

## Give the tools to your model

```python
from loanlinkprep_preflight import openai_chat_tools, anthropic_tools, gemini_function_declarations, handle_tool_call

tools = anthropic_tools()                 # or openai_chat_tools(), gemini_function_declarations()
# ...when the model asks for a tool call:
output_json = handle_tool_call(name, arguments)
```

## Or connect over MCP (no code)

```bash
claude mcp add --transport http loanlinkprep-preflight https://loanlinkprep.com/mcp
llp-preflight mcp-config            # prints configs for Cursor, VS Code, Windsurf, Gemini CLI, Antigravity
```

## CLI

```bash
llp-preflight scan contract.txt --fail-on caution
llp-preflight scan-files "**/SKILL.md" "**/mcp*.json" --fail-on high   # exit 3 if a trap is found
llp-preflight intel --category agent_poison
llp-preflight receipt saved-receipt.json --text-file contract.txt
llp-preflight tools-schema --format anthropic
```

Limits: about 8 scans per minute per network (the client waits and retries once on HTTP 429).
Results are general information, not legal or financial advice.

- Live registry & setup guide: https://loanlinkprep.com/ai-bar/connect/
- OpenAPI spec: https://loanlinkprep.com/openapi.json
