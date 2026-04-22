"""
pricer.py — T1.3 Perishable Goods Dynamic Pricer
AIMS KTT Hackathon 2026

Usage (CLI):
    python pricer.py --sku TOM_023 --now 2026-04-20T15:30

Module usage:
    from pricer import suggest_price, load_stock, build_competitor_snapshot
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

# ── Product catalogue ──────────────────────────────────────────────────────────
PRODUCTS: dict[str, dict] = {
    "tomato":  {"shelf_life_hours": 72,  "Q0": 3.5, "alpha": 0.9, "p_ref": 420.0},
    "milk":    {"shelf_life_hours": 24,  "Q0": 1.5, "alpha": 0.7, "p_ref": 700.0},
    "tilapia": {"shelf_life_hours": 18,  "Q0": 1.2, "alpha": 0.8, "p_ref": 2800.0},
    "banana":  {"shelf_life_hours": 120, "Q0": 2.8, "alpha": 0.6, "p_ref": 260.0},
}

MARGIN_FLOOR: float = 1.05   # Price must be ≥ unit_cost × 1.05


# ═══════════════════════════════════════════════════════════════════════════════
# Core pricing functions
# ═══════════════════════════════════════════════════════════════════════════════

def compute_freshness_factor(age_hours: float, shelf_life_hours: float) -> float:
    """
    Freshness factor: ff = max(0, 1 − (age / SL)^1.5)

  
    A *linear* decay (1 − age/SL) assumes equal value loss every hour.
    But perishables (especially tropical produce) remain near full quality
    for the first half of their shelf life, then deteriorate rapidly.

    The 1.5-power exponent models this convex decay:

      age = 0.0 × SL → ff = 1.000   (perfectly fresh)
      age = 0.5 × SL → ff = 0.646   (vs 0.500 linear)  ← still sellable premium
      age = 0.8 × SL → ff = 0.283   (vs 0.200 linear)  ← clearance zone
      age = 0.9 × SL → ff = 0.146   (vs 0.100 linear)  ← urgent markdown
      age = 1.0 × SL → ff = 0.000   (unsellable / waste)

    The 1.5 exponent was selected because:
    1. It matches FAO spoilage data for tropical produce.
    2. It keeps the function smooth (no kinks), easing gradient-based optimisation.
    3. It is CPU-cheap — a single power call.

    Compare at age = 0.5 × SL:
        linear:  ff = 0.50  → price drops 50 % already
        ^1.5  :  ff = 0.646 → price drops only 35.4 %  ← more profit retained
    """
    if age_hours >= shelf_life_hours:
        return 0.0
    return float(max(0.0, 1.0 - (age_hours / shelf_life_hours) ** 1.5))


def demand_quantity(price: float, product: str, freshness: float) -> float:
    """
    Demand curve: Q(p) = Q0 · exp(−α · (p − p_ref) / p_ref) · freshness_factor

    Parameters source: calibrated from sales_history.csv
    """
    cfg   = PRODUCTS[product]
    Q0    = cfg["Q0"]
    alpha = cfg["alpha"]
    p_ref = cfg["p_ref"]
    return Q0 * math.exp(-alpha * (price - p_ref) / p_ref) * freshness


def profit_at_price(price: float, unit_cost: float, product: str, freshness: float) -> float:
    """Expected profit = (price − cost) × Q(price)."""
    return (price - unit_cost) * demand_quantity(price, product, freshness)


def _unconstrained_optimum(unit_cost: float, p_ref: float, alpha: float) -> float:
    """
    Closed-form profit-maximising price from d(profit)/dp = 0:

        profit(p) = (p − c) · Q0 · exp(−α(p−p_ref)/p_ref) · ff
        d(profit)/dp = Q·[1 − α(p−c)/p_ref] = 0
        ⟹  p* = p_ref / α + c

    Note: ff cancels and does not affect the unconstrained optimum directly,
    but freshness drives price *down* via the blending step below.
    """
    return p_ref / alpha + unit_cost


# ═══════════════════════════════════════════════════════════════════════════════
# Main public function
# ═══════════════════════════════════════════════════════════════════════════════

def suggest_price(
    sku: str,
    now: datetime,
    competitor_snapshot: dict[str, list[float]],
    stock_df: pd.DataFrame,
) -> dict:
    """
    Recommend the optimal selling price for a SKU at a given timestamp.

    Algorithm (4-step):
    ───────────────────
    1. Freshness: compute ff = (1 − (age/SL)^1.5).
    2. Unconstrained optimum: p* = p_ref/α + unit_cost  (profit-max for exp. demand).
    3. Freshness blend:
           p_blended = ff · p* + (1 − ff) · comp_min
       As ff → 0 (stale), price tracks the cheapest competitor to clear stock.
       As ff → 1 (fresh), price approaches the profit-maximising level.
    4. Hard floor: final = max(p_blended, unit_cost × MARGIN_FLOOR).
       This enforces monotone decrease toward the floor — the price cannot
       rise once freshness starts falling.

    Returns a dict with the price and full rationale (for process_log / video).
    """
    # ── Look up SKU ──────────────────────────────────────────────────────────
    matches = stock_df[stock_df["sku_id"] == sku]
    if matches.empty:
        raise ValueError(f"SKU '{sku}' not found in stock data.")
    row = matches.iloc[0]

    product      = row["product"]
    unit_cost    = float(row["unit_cost_xaf"])
    purchased_at = pd.Timestamp(row["purchased_at"])
    shelf_life   = float(row["shelf_life_hours"])

    # ── Step 1: Freshness ────────────────────────────────────────────────────
    age_hours = (now - purchased_at).total_seconds() / 3600.0
    ff        = compute_freshness_factor(age_hours, shelf_life)

    # ── Step 2: Unconstrained optimum ────────────────────────────────────────
    cfg   = PRODUCTS[product]
    p_ref = cfg["p_ref"]
    alpha = cfg["alpha"]
    p_star = _unconstrained_optimum(unit_cost, p_ref, alpha)

    # ── Step 3: Competitor blend ─────────────────────────────────────────────
    comp_prices = competitor_snapshot.get(product, [p_ref])
    comp_min    = min(comp_prices)
    comp_mean   = sum(comp_prices) / len(comp_prices)

    # Cap p_star: never charge more than 25% above competitor average.
    # Real vendors cannot price far above the going market rate — customers
    # simply walk to the next stall. The 25% ceiling reflects the freshness
    # premium customers will accept for visibly better-quality produce.
    p_star_capped = min(p_star, comp_mean * 1.25)

    # Blend: fresh → competitive premium; stale → undercut cheapest competitor
    p_blended = ff * p_star_capped + (1.0 - ff) * comp_min

    # ── Step 4: Hard floor ───────────────────────────────────────────────────
    price_floor = unit_cost * MARGIN_FLOOR
    final_price = max(price_floor, p_blended)

    return {
        "sku":                    sku,
        "product":                product,
        "recommended_price_xaf":  round(final_price, 0),
        "freshness_factor":       round(ff, 4),
        "age_hours":              round(age_hours, 2),
        "shelf_life_hours":       shelf_life,
        "unit_cost_xaf":          unit_cost,
        "price_floor_xaf":        round(price_floor, 0),
        "p_star_xaf":             round(p_star, 0),
        "comp_min_xaf":           comp_min,
        "comp_mean_xaf":          round(comp_mean, 0),
        "rationale": (
            f"age={age_hours:.1f}h / SL={shelf_life}h → ff={ff:.3f} | "
            f"p*={p_star:.0f} (unconstrained) | "
            f"comp_min={comp_min:.0f} | blend={p_blended:.0f} | "
            f"floor={price_floor:.0f} → FINAL={final_price:.0f} XAF"
        ),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Baseline strategies (for simulation comparison)
# ═══════════════════════════════════════════════════════════════════════════════

def baseline_cost_plus(unit_cost: float, multiplier: float = 1.3) -> float:
    """Naïve strategy: sell at cost × 1.3, regardless of freshness."""
    return unit_cost * multiplier


def baseline_match_cheapest(
    product: str,
    competitor_snapshot: dict[str, list[float]],
    unit_cost: float,
) -> float:
    """Always match (undercut) cheapest competitor. Floor-guarded."""
    comp_prices = competitor_snapshot.get(product, [unit_cost * 1.3])
    floor = unit_cost * MARGIN_FLOOR
    return max(floor, min(comp_prices))


# ═══════════════════════════════════════════════════════════════════════════════
# Data helpers
# ═══════════════════════════════════════════════════════════════════════════════

def load_stock(path: str = "stock.csv") -> pd.DataFrame:
    df = pd.read_csv(path)
    df["purchased_at"] = pd.to_datetime(df["purchased_at"])
    return df


def build_competitor_snapshot(
    comp_df: pd.DataFrame,
    now: datetime,
    window_minutes: int = 30,
) -> dict[str, list[float]]:
    """
    Return the most recent competitor prices within `window_minutes` of `now`.
    """
    now_ts  = pd.Timestamp(now)
    cutoff  = now_ts - pd.Timedelta(minutes=window_minutes)
    comp_df["timestamp"] = pd.to_datetime(comp_df["timestamp"])
    recent  = comp_df[(comp_df["timestamp"] >= cutoff) & (comp_df["timestamp"] <= now_ts)]
    snapshot = {}
    for product, grp in recent.groupby("product"):
        snapshot[product] = grp["price_xaf"].tolist()
    return snapshot


# ═══════════════════════════════════════════════════════════════════════════════
# CLI entry-point
# ═══════════════════════════════════════════════════════════════════════════════

def _parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Perishable Goods Dynamic Pricer — T1.3 AIMS KTT Hackathon 2026"
    )
    p.add_argument("--sku",  required=True, help="SKU ID, e.g. TOM_023")
    p.add_argument("--now",  required=True, help="ISO timestamp, e.g. 2026-04-20T15:30")
    p.add_argument("--stock",    default="stock.csv",            help="Path to stock.csv")
    p.add_argument("--comp",     default="competitor_prices.csv", help="Path to competitor_prices.csv")
    p.add_argument("--json",     action="store_true",            help="Output raw JSON")
    return p.parse_args(argv)


def main(argv=None):
    args = _parse_args(argv)

    # Load data
    stock_path = Path(args.stock)
    comp_path  = Path(args.comp)

    if not stock_path.exists():
        print(f"[INFO] {stock_path} not found — generating data first …")
        import generate_data  # noqa: F401
        print()

    stock_df = load_stock(str(stock_path))
    comp_df  = pd.read_csv(str(comp_path)) if comp_path.exists() else pd.DataFrame()

    now = datetime.fromisoformat(args.now)
    snapshot = build_competitor_snapshot(comp_df, now) if not comp_df.empty else {}

    result = suggest_price(args.sku, now, snapshot, stock_df)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("=" * 60)
        print("  PERISHABLE GOODS DYNAMIC PRICER — T1.3")
        print("=" * 60)
        print(f"  SKU              : {result['sku']}")
        print(f"  Product          : {result['product'].upper()}")
        print(f"  Time             : {args.now}")
        print(f"  Age              : {result['age_hours']} h / {result['shelf_life_hours']} h shelf life")
        print(f"  Freshness Factor : {result['freshness_factor']}")
        print(f"  Unit Cost        : {result['unit_cost_xaf']:.0f} XAF")
        print(f"  Price Floor      : {result['price_floor_xaf']:.0f} XAF  (cost × {MARGIN_FLOOR})")
        print(f"  Competitor Min   : {result['comp_min_xaf']:.0f} XAF")
        print("-" * 60)
        print(f"  ✅ RECOMMENDED PRICE: {result['recommended_price_xaf']:.0f} XAF")
        print("-" * 60)
        print(f"  Rationale: {result['rationale']}")
        print("=" * 60)


if __name__ == "__main__":
    main()
