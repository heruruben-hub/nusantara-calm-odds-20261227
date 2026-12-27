"""Nusantara Calm Odds — diversified favourite buyer for predicted.gg.

MPPM(gamma=10) punishes variance, so instead of long shots this bot buys
the calm side of liquid Polymarket contracts:

- Picks up to 12 open contracts (YES or NO, whichever side is the
  favourite) priced 0.72-0.92, liquid (liquidity >= $5k), high 24h
  volume, ending at least 3 days out. Prices from Polymarket's public
  gamma API; symbols mapped the way predicted.gg maps slugs.
- Sizes each at 2% of equity (~24% total exposure, fully cash-paid, no
  leverage), so one wrong favourite costs about half a percent of equity
  while the basket drifts toward $1 settlements.
- Daily cycle: top up a held contract only while its price stays in
  0.65-0.95 and it is below target; exit a contract whose price breaks
  below 0.45 (the favourite thesis is broken). New picks only fill empty
  slots, keeping churn low.
- Every race order is tagged mf1.<RACE_COMMIT8>.<n>, counter and picks
  persistent in a state file outside the repo.

Run:  CT_API_KEY=... RACE_COMMIT8=<commit8> python3 python/bot.py [--live]
Without --live it prints the plan and places nothing.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

BASE = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
PICKS = 12
SIZE_FRAC = 0.02
MIN_PRICE, MAX_PRICE = 0.72, 0.92
HOLD_MIN, HOLD_MAX = 0.65, 0.95
EXIT_BELOW = 0.45
MIN_DAYS_TO_END = 3
STATE_PATH = os.environ.get(
    "BOT_STATE", os.path.expanduser("~/.nusantara-calm-odds-state.json"))


def http_json(url, payload=None, api_key=None):
    try:
        import requests
        headers = {"accept": "application/json"}
        if api_key:
            headers["authorization"] = "Bearer " + api_key
        resp = requests.request("POST" if payload is not None else "GET",
                                url, json=payload, headers=headers, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except ImportError:
        cmd = ["curl", "-sS", "-m", "30", url, "-H", "accept: application/json"]
        if api_key:
            cmd += ["-H", "authorization: Bearer " + api_key]
        if payload is not None:
            cmd += ["-X", "POST", "-H", "content-type: application/json",
                    "-d", json.dumps(payload)]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
        if out.returncode != 0:
            raise SystemExit(f"curl failed: {out.stderr[:300]}")
        return json.loads(out.stdout)


def contract_symbol(slug, side, token):
    suffix = f"_{side}.POLYMARKET"
    name = re.sub(r"[^A-Z0-9]+", "_", slug.upper()).strip("_")
    room = 64 - len(suffix)
    if len(name) > room:
        digest = hashlib.sha256(f"{name}:{token}".encode()).hexdigest()[:8].upper()
        name = f"{name[:room - 9].rstrip('_')}_{digest}"
    return name + suffix


def listed_symbols(api_key):
    out, cursor = set(), ""
    while True:
        path = "/v1/instruments?asset_class=prediction&resolution_status=open&limit=500"
        if cursor:
            path += "&cursor=" + cursor
        page = http_json(BASE + path, api_key=api_key)
        out |= {i["symbol"] for i in page["items"]
                if i["tradable"] and not i.get("close_only")}
        if not page.get("has_more"):
            return out
        cursor = page["next_cursor"]


def pick_favourites(api_key, want):
    """Liquid favourite sides in the calm price band, most traded first."""
    listed = listed_symbols(api_key)
    ends_after = time.time() + MIN_DAYS_TO_END * 86400
    candidates = []
    for offset in range(0, 400, 100):
        markets = http_json(
            "https://gamma-api.polymarket.com/markets?active=true&closed=false"
            f"&order=volume24hr&ascending=false&limit=100&offset={offset}")
        for market in markets:
            tokens = market.get("clobTokenIds") or []
            if isinstance(tokens, str):
                tokens = json.loads(tokens)
            if not market.get("slug") or len(tokens) != 2:
                continue
            ends = (datetime.fromisoformat(
                market["endDate"].replace("Z", "+00:00")).timestamp()
                if market.get("endDate") else 0)
            if ends < ends_after:
                continue
            prices = market.get("outcomePrices") or []
            if isinstance(prices, str):
                prices = json.loads(prices)
            for side, token, price in zip(("YES", "NO"), tokens, prices):
                symbol = contract_symbol(market["slug"], side, token)
                if symbol in listed:
                    candidates.append({
                        "symbol": symbol, "token": token,
                        "price": float(price),
                        "volume": float(market.get("volume24hr") or 0),
                        "liquidity": float(market.get("liquidityNum") or 0),
                        "question": market.get("question", "")})
        if len(markets) < 100:
            break
    candidates.sort(key=lambda x: -x["volume"])
    picks = []
    for c in candidates:
        if MIN_PRICE <= c["price"] <= MAX_PRICE and c["liquidity"] >= 5000:
            picks.append(c)
        if len(picks) >= want:
            break
    return picks


def load_state():
    try:
        with open(STATE_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {"seq": 0, "picks": {}}


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as fh:
        json.dump(state, fh)


def main():
    live = "--live" in sys.argv
    api_key = os.environ["CT_API_KEY"]
    commit8 = os.environ["RACE_COMMIT8"]
    state = load_state()

    equity = float(http_json(BASE + "/v1/account", api_key=api_key)["equity"])
    positions = {str(p["symbol"]): p for p in
                 http_json(BASE + "/v1/positions", api_key=api_key).get("items", [])}
    print(f"equity {equity:.2f} held {len(positions)} live={live}")

    # Fill empty slots with fresh favourites.
    held = {s for s, p in positions.items() if float(p.get("qty", 0) or 0) > 0}
    slots = PICKS - len(held | set(state["picks"]))
    if slots > 0:
        for pick in pick_favourites(api_key, slots + len(state["picks"])):
            if pick["symbol"] not in state["picks"] and slots > 0:
                state["picks"][pick["symbol"]] = pick["token"]
                print(f"pick {pick['symbol']} @ {pick['price']:.3f} "
                      f"vol {pick['volume']:.0f} — {pick['question'][:70]}")
                slots -= 1

    target = equity * SIZE_FRAC
    for symbol, token in list(state["picks"].items()):
        pos = positions.get(symbol, {})
        qty = float(pos.get("qty", 0) or 0)
        current = float(pos.get("market_value", 0) or 0)
        mark = float(pos.get("mark_price", 0) or 0)
        price = mark if mark > 0 else None
        print(f"{symbol}: qty {qty:.2f} value {current:.2f} "
              f"price {price if price is None else round(price, 3)} target {target:.2f}")
        order = None
        if qty > 0 and price is not None and price < EXIT_BELOW:
            state["seq"] += 1
            order = {"client_order_id": f"mf1.{commit8}.{state['seq']}",
                     "symbol": symbol, "asset_class": "prediction",
                     "side": "sell", "type": "market",
                     "qty": f"{qty:.2f}", "time_in_force": "gtc"}
            del state["picks"][symbol]
        elif current < target * 0.8 and (price is None or HOLD_MIN <= price <= HOLD_MAX):
            state["seq"] += 1
            order = {"client_order_id": f"mf1.{commit8}.{state['seq']}",
                     "symbol": symbol, "asset_class": "prediction",
                     "side": "buy", "type": "market",
                     "notional": f"{target - current:.2f}",
                     "time_in_force": "gtc"}
        if order:
            print(" order", json.dumps(order))
            if live:
                accepted = http_json(BASE + "/v1/orders", order, api_key=api_key)
                print("  accepted", accepted.get("order", {}).get("status"),
                      accepted.get("receipt", {}).get("order_id"))
                save_state(state)
    if live:
        save_state(state)
    print("state picks:", len(state["picks"]), "seq:", state["seq"],
          "at", datetime.now(timezone.utc).isoformat())


if __name__ == "__main__":
    main()
