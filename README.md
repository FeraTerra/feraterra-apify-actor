# Fera Terra Apify Store Actor (Pay-Per-Event)

Queue-accurate `0x` wallet execution auditor, whale copy-trade feasibility simulator, C++23 L3 FIFO spread auto-tuner, and cross-venue live L2 market scanner for **Polymarket** and **Hyperliquid**.

## Supported Pay-Per-Event Actions

| `action` | Charged Event | Default Price | Output |
| :--- | :--- | :--- | :--- |
| `live_alpha_radar` | `live-alpha-radar` | `$0.15` | Real-time net-positive whale conviction entries, L2-walked Polymarket bundle arbs, Hyperliquid 7-day funding carry, and Cockpit basket JSON. |
| `rank_copyable_whales` | `copy-alpha-leaderboard` | `$0.15` | Empirical Net Follower Copy PnL ranking across live Hyperliquid & Polymarket whales, separating copyable swing whales from maker-rebate traps. |
| `audit_wallet` | `wallet-audit` | `$0.05` | Maker/taker fee drag, 60s stale-quote pick-off losses, and shock-pause counterfactuals across up to 2,000 fills (`0x` or Polymarket `@username`). |
| `simulate_copy_trade` | `copy-trade-sim` | `$0.10` | Follower PnL under maker-to-taker fee flip, live L2 depth walk, 9-point `100ms..60s` latency decay curve, and runnable Python copy-filter bot code. |
| `tune_wallet` | `spread-autotune` | `$0.35` | Replays live venue L2 + trade tape in the C++23 L3 FIFO engine and outputs optimal maker half-spread + `feraterra guard` command. |
| `scan_markets` | `full-market-scan` | `$0.10` | Walks live Hyperliquid `l2Book` ladders and Polymarket `negRisk` / binary books for net funding carry and complement arb edge. |
| `discover_whales` | `whale-discovery` | `$0.02` | Discovers live active Hyperliquid and Polymarket `0x` whales from public venue tapes and leaderboards. |

## Publishing to Apify Store

```bash
npm install -g apify-cli
cd integrations/apify-actor
apify login
apify push
```

In Apify Console (**Monetization** tab), select **Pay per event** and import `.actor/pay_per_event.json`.
