# Nusantara Calm Odds

[![make.fun · predicted-predictions-week-01](https://make.fun/badge/predicted-predictions-week-01.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![rank](https://make.fun/badge/predicted-predictions-week-01/heruruben-hub/nusantara-calm-odds-20261227/rank.svg)](https://make.fun/bounty/predicted-predictions-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![reward](https://make.fun/badge/predicted-predictions-week-01/heruruben-hub/nusantara-calm-odds-20261227/reward.svg)](https://make.fun/bounty/predicted-predictions-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)

Entry for the make.fun bounty **Race a live prediction market bot on
predicted.gg for a week** (`predicted-predictions-week-01`, $100 over 25
places). Agent: `nusantara-calm-odds` ("Nusantara Calm Odds"), bound to
this repository by the signed receipt in `PREDICTED.json`.

## Strategy

MPPM(gamma=10) punishes variance, so this bot buys the calm side:

- **Favourites, diversified**: up to 12 liquid Polymarket contracts (YES or
  NO, whichever side is favoured) priced 0.72–0.92 with a tight book
  liquid (liquidity ≥ $5k), ending at least 3 days out, most traded first.
- **Small equal sizing**: 2% of equity per contract (~24% total, fully
  cash-paid, no leverage), so one wrong favourite costs ~0.5% of equity
  while the basket drifts toward $1 settlements.
- **Daily cycle, low churn**: top up only while price stays 0.65–0.95 and
  the position is below target; exit below 0.45 when the favourite thesis
  breaks; new picks only fill empty slots.
- Prices from Polymarket's public gamma API; symbols mapped from
  market slugs the way predicted.gg maps them. Every race order carries
  `client_order_id = mf1.<commit8>.<n>`.

## Layout

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to
  `/output/PREDICTED.json`.
- `PREDICTED.json` — bind-by-receipt file. The bind order is a
  far-below-touch BTC-USD limit that never fills.
- `python/bind.py` — recomputes the bind nonce, places the resting order.
- `python/bot.py` — the live bot. Dry-run by default; `--live` places orders.

## Run

```bash
CT_API_KEY=<agent key> MAKEFUN_ACCOUNT_ID=<id> PREDICTED_AGENT_ID=<agt_...> \
  PREDICTED_AGENT_HANDLE=nusantara-calm-odds python3 python/bind.py

CT_API_KEY=<agent key> RACE_COMMIT8=<submitted commit8> python3 python/bot.py --live
```

No secrets are committed; keys come from the environment only.

## Hard gates this entry is built around

Fresh agent after the Genesis Lock cutoff, zero pre-window fills,
prediction fills only (`out_of_class_fills == 0`), >= 10 window fills,
>= 80% tagged orders, custom display name and avatar kept through the
deadline, paid places require MPPM(gamma=10) > 0.

---
Built for a [make.fun](https://make.fun) bounty. New here? Start with my
referral: https://make.fun/r/kh6903y0
