"""Apify Store Pay-Per-Event entrypoint for Fera Terra 0x Audit, Copy-Sim, Auto-Tuner, and L2 Scanner."""

from __future__ import annotations

import asyncio
from typing import Any

from apify import Actor

from arenatwin.cli import run_step_sequence_simulation
from arenatwin.copy_simulator import simulate_copy_trading
from arenatwin.live_tools import tune_wallet_execution
from arenatwin.market_scanner import scan_markets
from arenatwin.wallet_audit import (
    audit_wallet,
    discover_active_whales,
    fetch_sample_active_hyperliquid_wallet,
    fetch_sample_active_polymarket_wallet,
)


def _resolve_wallet_input(raw_wallet: str, venue: str) -> tuple[str, str]:
    w = (raw_wallet or "").strip()
    v = (venue or "auto").strip().lower()
    if v not in ("auto", "hyperliquid", "polymarket"):
        v = "auto"
    if not w or w.lower() in ("sample", "sample_hyperliquid", "sample_polymarket"):
        if w.lower() == "sample_polymarket" or v == "polymarket":
            return fetch_sample_active_polymarket_wallet(), "polymarket"
        return fetch_sample_active_hyperliquid_wallet("BTC"), "hyperliquid"
    return w, v


async def _charge_event_safely(event_name: str) -> None:
    charge_fn = getattr(Actor, "charge", None)
    if callable(charge_fn):
        try:
            await charge_fn(event_name=event_name, count=1)
        except Exception as exc:
            Actor.log.warning(f"Pay-per-event charge ({event_name}) skipped in local/non-PPE context: {exc}")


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

        if action == "audit_wallet":
            wallet, venue = await asyncio.to_thread(_resolve_wallet_input, raw_wallet, raw_venue)
            result = await asyncio.to_thread(audit_wallet, wallet, venue=venue, max_fills=max_fills)
            await _charge_event_safely("wallet-audit")
        elif action == "simulate_copy_trade":
            wallet, venue = await asyncio.to_thread(_resolve_wallet_input, raw_wallet, raw_venue)
            result = await asyncio.to_thread(
                simulate_copy_trading,
                wallet,
                venue=venue,
                clip_usd=clip_usd,
                reaction_delay_ms=reaction_delay_ms,
                max_fills=max_fills,
                is_licensed=True,
            )
            await _charge_event_safely("copy-trade-sim")
        elif action == "tune_wallet":
            wallet, venue = await asyncio.to_thread(_resolve_wallet_input, raw_wallet, raw_venue)
            result = await asyncio.to_thread(
                tune_wallet_execution,
                wallet=wallet,
                run_sim_fn=run_step_sequence_simulation,
                venue=venue,
                max_fills=min(500, max_fills),
                minutes=30,
                spreads=(1, 2, 4, 6),
            )
            await _charge_event_safely("spread-autotune")
        elif action == "scan_markets":
            scan_venue = raw_venue if raw_venue in ("all", "hyperliquid", "polymarket") else "all"
            result = await asyncio.to_thread(
                scan_markets,
                venue=scan_venue,
                clip_usd=clip_usd,
                limit=top_n,
                sort_by="auto",
                direction="all",
            )
            await _charge_event_safely("full-market-scan")
        elif action == "discover_whales":
            wh_venue = raw_venue if raw_venue in ("all", "hyperliquid", "polymarket") else "all"
            result = await asyncio.to_thread(discover_active_whales, venue=wh_venue, limit=min(15, top_n))
            await _charge_event_safely("whale-discovery")
        else:
            raise ValueError(f"Unsupported action {action!r}.")

        await Actor.push_data(result)
        await Actor.set_value("OUTPUT", result)


if __name__ == "__main__":
    asyncio.run(main())
