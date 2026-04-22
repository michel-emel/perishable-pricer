"""
generate_data.py — Realistic synthetic data for T1.3
120 SKUs (30 per product) representing different batches/suppliers
at Marché Mfoundi, Yaoundé — Cameroonian market scale.

Run: python generate_data.py
"""

import math, random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

SEED = 42
rng  = np.random.default_rng(SEED)
random.seed(SEED)

SIM_START = datetime(2026, 4, 20, 6, 0)   # Monday 06:00 CAT

# ── Realistic product catalogue (Yaoundé 2026 prices, XAF) ────────────────────
PRODUCTS = {
    "tomato":  {
        "shelf_life_hours": 72,
        "cost_range":       (280, 350),   # XAF/kg
        "p_ref":            420,
        "Q0":               3.5,          # kg sold/hour at p_ref
        "alpha":            0.9,
        "qty_range":        (2, 8),       # kg per batch/SKU
        "unit":             "kg",
        "n_sku":            30,
    },
    "milk":    {
        "shelf_life_hours": 24,
        "cost_range":       (450, 550),   # XAF/L
        "p_ref":            700,
        "Q0":               1.5,
        "alpha":            0.7,
        "qty_range":        (1, 5),       # litres per batch
        "unit":             "L",
        "n_sku":            30,
    },
    "tilapia": {
        "shelf_life_hours": 18,
        "cost_range":       (1600, 2000), # XAF/kg
        "p_ref":            2800,
        "Q0":               1.2,
        "alpha":            0.8,
        "qty_range":        (1, 4),       # kg per batch
        "unit":             "kg",
        "n_sku":            30,
    },
    "banana":  {
        "shelf_life_hours": 120,
        "cost_range":       (120, 180),   # XAF/kg
        "p_ref":            260,
        "Q0":               2.8,
        "alpha":            0.6,
        "qty_range":        (3, 10),      # kg per bunch batch
        "unit":             "kg",
        "n_sku":            30,
    },
}

SKU_PREFIX = {"tomato":"TOM","milk":"MLK","tilapia":"TIL","banana":"BAN"}
SUPPLIERS  = [
    "Marché Central Yaoundé", "Fournisseur Bafoussam",
    "Coopérative Adamaoua",   "Ferme Obala",
    "Grossiste Douala",       "Producteur Mbalmayo",
]
N_STALLS = 8

def _morning_premium(hour: int) -> float:
    return 1.0 + 0.08 * math.exp(-0.5 * ((hour - 8) / 2.0) ** 2)


# ── 1. stock.csv — 120 SKUs ───────────────────────────────────────────────────
def generate_stock() -> pd.DataFrame:
    """
    120 SKUs = 30 per product.
    Each SKU is a separate purchase batch with its own age, cost, quantity.
    - Tomato batches: 0–58h old (may span 1–2 days of purchasing)
    - Milk batches:   0–20h old (bought same day or yesterday morning)
    - Tilapia batches:0–15h old (bought at dawn, very fresh)
    - Banana batches: 12–96h old (wholesaler stock, varies)
    """
    rows = []
    age_max = {
        "tomato":  58,    # up to 80% of 72h shelf life
        "milk":    20,    # up to 83% of 24h shelf life
        "tilapia": 15,    # up to 83% of 18h shelf life
        "banana":  96,    # up to 80% of 120h shelf life
    }

    for product, cfg in PRODUCTS.items():
        for i in range(cfg["n_sku"]):
            hours_ago    = float(rng.uniform(0, age_max[product]))
            purchased_at = SIM_START - timedelta(hours=hours_ago)
            unit_cost    = round(float(rng.uniform(*cfg["cost_range"])), 0)
            quantity     = int(rng.integers(*cfg["qty_range"]))
            sku_id       = f"{SKU_PREFIX[product]}_{i+1:03d}"

            rows.append({
                "sku_id":           sku_id,
                "product":          product,
                "purchased_at":     purchased_at.strftime("%Y-%m-%dT%H:%M"),
                "quantity":         quantity,
                "unit_cost_xaf":    unit_cost,
                "shelf_life_hours": cfg["shelf_life_hours"],
                "supplier":         random.choice(SUPPLIERS),
            })

    df = pd.DataFrame(rows)
    df.to_csv("stock.csv", index=False)
    print(f"stock.csv -> {len(df)} rows (120 SKUs: 30 per product)")
    return df


# ── 2. competitor_prices.csv ──────────────────────────────────────────────────
def generate_competitor_prices() -> pd.DataFrame:
    stall_bias = {s: float(rng.uniform(0.88, 1.12)) for s in range(1, N_STALLS + 1)}
    rows = []
    for h in range(48):
        ts          = SIM_START + timedelta(hours=h)
        hour_of_day = ts.hour
        mp          = _morning_premium(hour_of_day)
        for product, cfg in PRODUCTS.items():
            for stall in range(1, N_STALLS + 1):
                osc   = float(rng.uniform(0.88, 1.12))
                price = round(
                    cfg["p_ref"] * mp * stall_bias[stall] * osc / 5
                ) * 5
                price = max(cfg["cost_range"][0] * 1.05, price)
                rows.append({
                    "timestamp": ts.strftime("%Y-%m-%dT%H:%M"),
                    "stall_id":  f"STALL_{stall:02d}",
                    "product":   product,
                    "price_xaf": price,
                })
    df = pd.DataFrame(rows)
    df.to_csv("competitor_prices.csv", index=False)
    print(f"competitor_prices.csv → {len(df)} rows  "
          f"({N_STALLS} stalls × 48h × {len(PRODUCTS)} products)")
    return df


# ── 3. sales_history.csv ──────────────────────────────────────────────────────
def generate_sales_history() -> pd.DataFrame:
    rows = []
    for day in range(7):
        for product, cfg in PRODUCTS.items():
            stock     = sum(int(rng.integers(*cfg["qty_range"])) for _ in range(cfg["n_sku"]))
            unit_cost = float(rng.uniform(*cfg["cost_range"]))
            for h in range(12):
                ts    = SIM_START - timedelta(days=7-day) + timedelta(hours=h)
                ff    = max(0.0, 1.0 - (h / cfg["shelf_life_hours"]) ** 1.5)
                price = unit_cost * 1.3
                dow_f = [0.7, 0.9, 1.0, 1.0, 1.2, 1.3, 0.8][day % 7]
                q     = min(stock, max(0, round(
                    cfg["Q0"] * math.exp(-cfg["alpha"] * (price-cfg["p_ref"])/cfg["p_ref"])
                    * ff * dow_f + float(rng.normal(0, 0.3)), 2)))
                if q > 0:
                    rows.append({
                        "product": product, "day": day+1, "hour": 6+h,
                        "price_xaf": round(price, 0),
                        "qty_sold":  q,
                        "revenue_xaf": round(price * q, 0),
                    })
                stock -= q
                if stock <= 0: break

    df = pd.DataFrame(rows)
    df.to_csv("sales_history.csv", index=False)
    print(f"sales_history.csv  → {len(df)} rows  (7 days calibration data)")
    return df


if __name__ == "__main__":
    print("Generating realistic Cameroonian market data …\n")
    generate_stock()
    generate_competitor_prices()
    generate_sales_history()
    print("\n✅  All 3 data files ready.")
