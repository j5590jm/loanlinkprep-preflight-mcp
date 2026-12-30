"""Example: an agent step that refuses to recommend a vendor contract until it passes a pre-flight check.

    python examples/vendor_contract_review.py contract.txt
"""
import json
import sys

from loanlinkprep_preflight import PreflightClient


def review(path: str) -> int:
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    result = PreflightClient().verify(text)

    print(f"Risk: {result['riskLevel']} ({result['riskScore']}/100)")
    for trap in result["matchedTraps"]:
        print(f"- {trap['title']}\n  Why: {trap['whyDangerous']}\n  Ask for instead: {trap['saferAlternative']}")

    # Keep the receipt with your agent's decision log so a reviewer can verify the check happened.
    with open(path + ".preflight-receipt.json", "w", encoding="utf-8") as fh:
        json.dump(
            {"verificationReceipt": result["verificationReceipt"], "submittedText": result["_client"]["submittedText"]},
            fh,
            indent=2,
        )
    return 0 if result["riskLevel"] == "CLEAN" else 3


if __name__ == "__main__":
    sys.exit(review(sys.argv[1]))
