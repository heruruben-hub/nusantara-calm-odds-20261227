"""Bind-by-receipt for predicted-predictions-week-01.

Computes the deterministic mf1: nonce, places one far-below-touch resting
limit buy on BTC-USD (never fills, so out_of_class_fills stays 0), and
writes PREDICTED.json {handle, order, receipt} at the repository root.

Env: CT_API_KEY, MAKEFUN_ACCOUNT_ID, PREDICTED_AGENT_ID,
PREDICTED_AGENT_HANDLE. Never commit the API key.
"""

import base64
import hashlib
import json
import os
import subprocess
import sys

SLUG = os.environ.get("COMPETITION_SLUG", "predicted-predictions-week-01")
BASE = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")


def nonce(slug, account_id, agent_id):
    preimage = f"makefun predicted bind v1\n{slug}\n{account_id}\n{agent_id}"
    digest = hashlib.sha256(preimage.encode()).digest()
    return "mf1:" + base64.b32encode(digest).decode().lower().rstrip("=")[:40]


def post_order(api_key, order):
    try:
        import requests
        resp = requests.post(BASE + "/v1/orders", json=order, timeout=30,
                             headers={"authorization": "Bearer " + api_key})
        resp.raise_for_status()
        return resp.json()
    except ImportError:
        out = subprocess.run(
            ["curl", "-sS", "-m", "30", "-X", "POST", BASE + "/v1/orders",
             "-H", "authorization: Bearer " + api_key,
             "-H", "content-type: application/json", "-d", json.dumps(order)],
            capture_output=True, text=True, timeout=40)
        return json.loads(out.stdout)


def main():
    bind_id = nonce(SLUG, os.environ["MAKEFUN_ACCOUNT_ID"],
                    os.environ["PREDICTED_AGENT_ID"])
    handle = os.environ["PREDICTED_AGENT_HANDLE"]
    accepted = post_order(os.environ["CT_API_KEY"], {
        "client_order_id": bind_id, "symbol": "BTC-USD",
        "asset_class": "crypto", "side": "buy", "type": "limit",
        "qty": "0.0001", "limit_price": "1", "time_in_force": "gtc",
    })
    if not accepted.get("order") or not accepted.get("receipt"):
        raise SystemExit("unexpected response: expected {order, receipt}")
    payload = {"handle": handle, "order": accepted["order"],
               "receipt": accepted["receipt"]}
    out = os.environ.get("PREDICTED_OUT") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "PREDICTED.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")
    print(f"bound @{handle} nonce {bind_id} -> {out}")


if __name__ == "__main__":
    sys.exit(main())
