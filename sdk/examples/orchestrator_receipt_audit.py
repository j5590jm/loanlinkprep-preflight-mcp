"""Example: an orchestrator that won't trust a subagent's "I checked it, it's safe" without proof.

The subagent must hand back the verificationReceipt and the exact text it scanned. The orchestrator
verifies the HMAC signature and the payload hash before acting.

    python examples/orchestrator_receipt_audit.py subagent-output.json
"""
import json
import sys

from loanlinkprep_preflight import PreflightClient


def audit(path: str) -> int:
    with open(path, encoding="utf-8") as fh:
        claim = json.load(fh)
    check = PreflightClient().verify_receipt(claim["verificationReceipt"], claim.get("submittedText"))
    if not check.get("valid"):
        print(f"REJECT: receipt invalid ({check.get('reason') or 'text does not match the scanned payload'})")
        return 3
    if check["riskLevel"] != "CLEAN":
        print(f"BLOCK: subagent's own scan found {check['riskLevel']}: {', '.join(check['matchedCodes'])}")
        return 3
    print(f"OK: verified clean scan from {check['verifiedIssuer']} at {check['checkedAt']}")
    return 0


if __name__ == "__main__":
    sys.exit(audit(sys.argv[1]))
