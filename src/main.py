"""Apify Store entrypoint for Fera Terra 0x Audit, Copy-Sim, Auto-Tuner, and L2 Scanner.

Supports both native Apify Pay-Per-Event (`Actor.charge`) AND Free-Store discovery mode with
`ft_live_...` license keys or `$0.25` x402 on-chain USDC (`base:0x...` / `arbitrum:0x...` / `polygon:0x...`).
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any
import urllib.error
import urllib.request

from apify import Actor

from arenatwin.alpha_radar import compute_live_alpha_radar
from arenatwin.copy_simulator import simulate_copy_trading
from arenatwin.license import resolve_license
from arenatwin.market_scanner import scan_markets
from arenatwin.wallet_audit import (
    audit_wallet,
    discover_active_whales,
    fetch_sample_active_hyperliquid_wallet,
    fetch_sample_active_polymarket_wallet,
    resolve_wallet_identifier,
)
from arenatwin.whale_leaderboard import rank_copyable_whales

BILLING_ORIGIN = "https://feraterra.app"
UPGRADE_METADATA = {
    "one_click_24h_pass_2usd_card": f"{BILLING_ORIGIN}/buy/pass_1d?src=apify_actor",
    "one_click_7d_pass_9usd_card": f"{BILLING_ORIGIN}/buy/pass_7d?src=apify_actor",
    "one_click_usdc_unlock_25c_or_2usd": f"{BILLING_ORIGIN}/radar",
    "x402_usdc_info": f"{BILLING_ORIGIN}/api/billing/x402-info",
    "cli_unlock_command": "pip install -U feraterra && feraterra unlock",
}


def _resolve_wallet_input(raw_wallet: str, venue: str) -> tuple[str, str]:
    w = (raw_wallet or "").strip()
    v = (venue or "auto").strip().lower()
    if v not in ("auto", "hyperliquid", "polymarket"):
        v = "auto"
    if not w or w.lower() in ("sample", "sample_hyperliquid", "sample_polymarket"):
        if w.lower() == "sample_polymarket" or v == "polymarket":
            return fetch_sample_active_polymarket_wallet(), "polymarket"
        return fetch_sample_active_hyperliquid_wallet("BTC"), "hyperliquid"
    res = resolve_wallet_identifier(w, venue=v)
    return str(res["wallet"]), str(res.get("venue") or v)


async def _try_apify_ppe_charge(event_name: str) -> bool:
    """Attempt native Apify Pay-Per-Event charge; return True only if Apify actually billed the event."""
    if not os.environ.get("APIFY_IS_AT_HOME"):
        return False
    charge_fn = getattr(Actor, "charge", None)
    if not callable(charge_fn):
        return False
    try:
        charge_res = await charge_fn(event_name=event_name, count=1)
        limit_reached = getattr(charge_res, "event_charge_limit_reached", False)
        if limit_reached:
            return False
        charged_cnt = getattr(charge_res, "charged_count", None)
        if charged_cnt is not None and int(charged_cnt) < 1:
            return False
        # Verify Actor is actually running in PAY_PER_EVENT pricing model
        pricing_model = (os.environ.get("ACTOR_PRICING_MODEL") or "").strip().upper()
        return pricing_model == "PAY_PER_EVENT"
    except Exception as exc:
        Actor.log.info(f"Apify PPE not active ({event_name}): {exc}")
        return False


def _has_valid_ft_license(raw_key: str) -> bool:
    cleaned = (raw_key or "").strip()
    if not cleaned:
        return False
    claims, limits = resolve_license(license_key=cleaned, env={"FERATERRA_LICENSE_KEY": cleaned})
    return claims is not None and limits.tier != "hobby"


def _proxy_paid_remote_call(path: str, payload: dict[str, Any] | None, lic_key: str, pay_tx: str) -> dict[str, Any]:
    hdrs = {"User-Agent": "FeraTerra-Apify-Actor/1.3.7", "Accept": "application/json"}
    if lic_key:
        hdrs["X-FeraTerra-License"] = lic_key
    if pay_tx:
        hdrs["X-Payment-Tx"] = pay_tx
    data = None
    method = "GET"
    if payload is not None:
        method = "POST"
        data = json.dumps(payload).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{BILLING_ORIGIN}{path}", data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw_err = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw_err)
            if isinstance(parsed, dict):
                parsed.setdefault("upgrade_options", UPGRADE_METADATA)
                return parsed
        except ValueError:
            return {"ok": False, "status": exc.code, "error": raw_err, "upgrade_options": UPGRADE_METADATA}
        return {"ok": False, "status": exc.code, "upgrade_options": UPGRADE_METADATA}


async def main() -> None:
    async with Actor:
        actor_input: dict[str, Any] = await Actor.get_input() or {}
        action = str(actor_input.get("action") or "simulate_copy_trade").strip().lower()
        raw_wallet = str(actor_input.get("wallet") or "sample").strip()
        raw_venue = str(actor_input.get("venue") or "auto").strip().lower()
        clip_usd = float(actor_input.get("clip_usd") or 1000.0)
        reaction_delay_ms = float(actor_input.get("reaction_delay_ms") or 2000.0)
        max_fills = max(10, min(2000, int(actor_input.get("max_fills") or 250)))
        top_n = max(1, min(60, int(actor_input.get("top") or 15)))
        lic_key = str(actor_input.get("license_key") or "").strip()
        pay_tx = str(actor_input.get("usdc_payment_tx") or "").strip()

        has_key = _has_valid_ft_license(lic_key)

        if action == "audit_wallet":
            ppe_ok = await _try_apify_ppe_charge("wallet-audit")
            wallet, venue = await asyncio.to_thread(_resolve_wallet_input, raw_wallet, raw_venue)
            eff_fills = max_fills if (ppe_ok or has_key) else min(250, max_fills)
            result = await asyncio.to_thread(audit_wallet, wallet, venue=venue, max_fills=eff_fills)
            result["interactive_audit_url"] = f"{BILLING_ORIGIN}/audit?wallet={wallet}&venue={venue}"
            if not (ppe_ok or has_key):
                result["upgrade_options"] = UPGRADE_METADATA

        elif action == "simulate_copy_trade":
            ppe_ok = await _try_apify_ppe_charge("copy-trade-sim")
            wallet, venue = await asyncio.to_thread(_resolve_wallet_input, raw_wallet, raw_venue)
            if ppe_ok or has_key:
                result = await asyncio.to_thread(
                    simulate_copy_trading,
                    wallet,
                    venue=venue,
                    clip_usd=clip_usd,
                    reaction_delay_ms=reaction_delay_ms,
                    max_fills=max_fills,
                    is_licensed=True,
                )
            elif pay_tx:
                result = await asyncio.to_thread(
                    _proxy_paid_remote_call,
                    "/api/audit/copy",
                    {
                        "wallet": wallet,
                        "venue": venue,
                        "clip_usd": clip_usd,
                        "reaction_delay_ms": reaction_delay_ms,
                        "max_fills": max_fills,
                        "full_matrix": True,
                    },
                    lic_key,
                    pay_tx,
                )
            else:
                result = await asyncio.to_thread(
                    simulate_copy_trading,
                    wallet,
                    venue=venue,
                    clip_usd=clip_usd,
                    reaction_delay_ms=reaction_delay_ms,
                    max_fills=min(50, max_fills),
                    is_licensed=False,
                )
                result["free_preview_capped_at_50_fills"] = max_fills > 50
                result["upgrade_options"] = UPGRADE_METADATA

        elif action == "tune_wallet":
            ppe_ok = await _try_apify_ppe_charge("spread-autotune")
            wallet, venue = await asyncio.to_thread(_resolve_wallet_input, raw_wallet, raw_venue)
            if ppe_ok:
                from arenatwin.cli import run_step_sequence_simulation
                from arenatwin.live_tools import tune_wallet_execution

                result = await asyncio.to_thread(
                    tune_wallet_execution,
                    wallet=wallet,
                    run_sim_fn=run_step_sequence_simulation,
                    venue=venue,
                    max_fills=min(500, max_fills),
                    minutes=30,
                    spreads=(1, 2, 4, 6),
                )
            else:
                result = await asyncio.to_thread(
                    _proxy_paid_remote_call,
                    "/api/audit/tune",
                    {"wallet": wallet, "venue": venue, "license_key": lic_key},
                    lic_key,
                    pay_tx,
                )

        elif action == "scan_markets":
            ppe_ok = await _try_apify_ppe_charge("full-market-scan")
            scan_venue = raw_venue if raw_venue in ("all", "hyperliquid", "polymarket") else "all"
            if ppe_ok or has_key:
                result = await asyncio.to_thread(
                    scan_markets,
                    venue=scan_venue,
                    clip_usd=clip_usd,
                    limit=top_n,
                    sort_by="auto",
                    direction="all",
                )
            elif pay_tx and top_n > 5:
                result = await asyncio.to_thread(
                    _proxy_paid_remote_call,
                    f"/api/scan?venue={scan_venue}&clip_usd={int(clip_usd)}&top={top_n}",
                    None,
                    lic_key,
                    pay_tx,
                )
            else:
                result = await asyncio.to_thread(
                    scan_markets,
                    venue=scan_venue,
                    clip_usd=clip_usd,
                    limit=min(5, top_n),
                    sort_by="auto",
                    direction="all",
                )
                result["free_preview_capped_at_top_5"] = top_n > 5
                result["upgrade_options"] = UPGRADE_METADATA

        elif action == "discover_whales":
            await _try_apify_ppe_charge("whale-discovery")
            wh_venue = raw_venue if raw_venue in ("all", "hyperliquid", "polymarket") else "all"
            result = await asyncio.to_thread(discover_active_whales, venue=wh_venue, limit=min(15, top_n))
            result["upgrade_options"] = UPGRADE_METADATA

        elif action == "rank_copyable_whales":
            ppe_ok = await _try_apify_ppe_charge("copy-alpha-leaderboard")
            lb_venue = raw_venue if raw_venue in ("all", "hyperliquid", "polymarket") else "all"
            is_unmasked = bool(ppe_ok or has_key)
            if pay_tx and not is_unmasked:
                result = await asyncio.to_thread(
                    _proxy_paid_remote_call,
                    f"/api/x402/whales?venue={lb_venue}&clip_usd={int(clip_usd)}&reaction_delay_ms={int(reaction_delay_ms)}&limit={min(16, top_n)}",
                    None,
                    lic_key,
                    pay_tx,
                )
            else:
                result = await asyncio.to_thread(
                    rank_copyable_whales,
                    venue=lb_venue,
                    clip_usd=clip_usd,
                    reaction_delay_ms=reaction_delay_ms,
                    limit=min(16, top_n),
                    is_licensed=is_unmasked,
                )
                if not is_unmasked:
                    result["upgrade_options"] = UPGRADE_METADATA

        elif action == "live_alpha_radar":
            ppe_ok = await _try_apify_ppe_charge("live-alpha-radar")
            rd_venue = raw_venue if raw_venue in ("all", "hyperliquid", "polymarket") else "all"
            is_unmasked = bool(ppe_ok or has_key)
            if pay_tx and not is_unmasked:
                result = await asyncio.to_thread(
                    _proxy_paid_remote_call,
                    f"/api/x402/radar?venue={rd_venue}&clip_usd={int(clip_usd)}&reaction_delay_ms={int(reaction_delay_ms)}&limit={min(24, top_n)}",
                    None,
                    lic_key,
                    pay_tx,
                )
            else:
                result = await asyncio.to_thread(
                    compute_live_alpha_radar,
                    venue=rd_venue,
                    clip_usd=clip_usd,
                    reaction_delay_ms=reaction_delay_ms,
                    limit=min(24, top_n),
                    is_licensed=is_unmasked,
                )
                if not is_unmasked:
                    result["upgrade_options"] = UPGRADE_METADATA
        else:
            raise ValueError(f"Unsupported action {action!r}.")

        await Actor.push_data(result)
        await Actor.set_value("OUTPUT", result)


if __name__ == "__main__":
    asyncio.run(main())
