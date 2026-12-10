# Fera Terra RapidAPI Hub Bundle (OpenAPI 3.0.3)

Ready-to-import OpenAPI `3.0.3` specification for listing Fera Terra's `0x` Whale Auditor, Copy-Trade Feasibility Simulator, Closed-Loop C++23 Spread Auto-Tuner, and Live Cross-Venue L2 Market Scanner on **RapidAPI Hub** (`Finance / Crypto`).

## 1-Minute Import in RapidAPI Studio

1. Open `https://rapidapi.com/studio` and click **Add New API**.
2. Set **Import Data From** to **OpenAPI** and upload `openapi-rapidapi.json`.
3. Under **Gateway / Transformations / Request Headers**, inject your internal upstream `X-FeraTerra-License` header (`ft_live_...` Team key) on paid plans (`Pro`, `Ultra`, `Mega`) so RapidAPI subscribers get full 2,000-fill copy-sims, 60-book L2 scans, and C++23 spread auto-tunes automatically without managing separate keys.
4. Under **Monetization / Plans**, configure Freemium tiers:
   - **Basic (`$0.00/mo`)**: `50` calls/day (free 250-fill wallet audits, whale discovery, and 5-book L2 previews).
   - **Pro (`$19.00/mo`)**: `1,500` calls/month + `$0.02` overage (includes `/api/audit/copy` 2,000 fills and `/api/scan?top=60`).
   - **Ultra (`$79.00/mo`)**: `10,000` calls/month + `$0.01` overage (includes `/api/audit/tune` C++23 spread auto-tuner).
   - **Mega (`$199.00/mo`)**: `50,000` calls/month + `$0.005` overage.
