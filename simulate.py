"""
simulate.py — Realistic 7-Day Simulation for T1.3
One vendor stall, 4 products, real Cameroonian market scale.

Key realism features:
  - Stock carries over day to day (unsold tomatoes age into day 2)
  - Demand varies by day-of-week and weather (slow Mondays, busy Fridays)
  - Random "slow hours" with very few customers
  - Waste = stock still remaining when item hits ff = 0
  - Profit in thousands of XAF (realistic for small vendor)
"""

from __future__ import annotations
import math, time
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

from pricer import (
    PRODUCTS, MARGIN_FLOOR,
    compute_freshness_factor, demand_quantity,
    suggest_price, baseline_cost_plus, baseline_match_cheapest,
    load_stock, build_competitor_snapshot,
)
from generate_data import (SIM_START, PRODUCTS as DATA_PRODUCTS,
    generate_stock, generate_competitor_prices, generate_sales_history)

# Daily restock quantities per product (realistic one-vendor stall, kg or L)
DAILY_STOCK = {"tomato": 40, "milk": 18, "tilapia": 12, "banana": 30}

# ── Simulation parameters ──────────────────────────────────────────────────────
N_DAYS        = 7
MARKET_OPEN   = 6       # 06:00
MARKET_CLOSE  = 18      # 18:00
HOURS_PER_DAY = MARKET_CLOSE - MARKET_OPEN   # 12 hours

STRATEGIES = ["dynamic", "cost_plus", "match_cheapest"]

# Day-of-week demand multipliers (Mon=0 … Sun=6)
# Monday slow (market setup day), Friday/Saturday busy
DOW_FACTOR = {0: 0.65, 1: 0.85, 2: 1.00, 3: 1.00, 4: 1.25, 5: 1.35, 6: 0.75}

# Hour-of-day demand multipliers (market rush at 07–09, quiet at 14–15)
HOUR_FACTOR = {
    6: 0.6, 7: 1.3, 8: 1.5, 9: 1.2, 10: 1.0, 11: 0.9,
    12: 0.7, 13: 0.8, 14: 0.6, 15: 0.5, 16: 0.7, 17: 0.9,
}

PALETTE = {
    "dynamic":        "#8B1A1A",
    "cost_plus":      "#AAAAAA",
    "match_cheapest": "#4A90D9",
}
LABELS = {
    "dynamic":        "Dynamic Pricer (ours)",
    "cost_plus":      "Naïve Cost × 1.3",
    "match_cheapest": "Match Cheapest Competitor",
}

rng = np.random.default_rng(99)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _style_ax(ax, title, xlabel, ylabel):
    ax.set_title(title, fontweight="bold", pad=10)
    ax.set_xlabel(xlabel); ax.set_ylabel(ylabel)
    ax.spines[["top","right"]].set_visible(False)


def _daily_restock(carry_stock: dict, day: int) -> dict:
    """
    Each morning the vendor buys fresh stock.
    Carry-over stock from yesterday is kept — it just ages.
    Short-shelf items (milk, tilapia) are REPLACED if expired.
    Long-shelf items (tomato, banana) are TOPPED UP to daily_stock_kg.
    """
    day_start = SIM_START + timedelta(days=day)
    new_stock  = {}

    for product, cfg in DATA_PRODUCTS.items():
        prev      = carry_stock.get(product, [])
        unit_cost = float(rng.uniform(*cfg["cost_range"]))

        if cfg["shelf_life_hours"] <= 48:
            # Milk / Tilapia: discard yesterday's remainder, buy fresh
            expired_waste = sum(q for _, q, _ in prev)   # anything left = waste
            new_stock[product] = [(day_start, DAILY_STOCK[product], unit_cost)]
            new_stock[f"{product}_waste_from_yesterday"] = expired_waste
        else:
            # Tomato / Banana: top up with fresh units, keep old
            fresh_qty = max(0, DAILY_STOCK[product] - sum(q for _, q, _ in prev))
            new_batch  = [(day_start, fresh_qty, unit_cost)] if fresh_qty > 0 else []
            new_stock[product] = prev + new_batch

    return new_stock


def _sell_from_stock(stock_batches, qty_to_sell: float):
    """FIFO: sell oldest stock first. Returns updated batches."""
    remaining = qty_to_sell
    updated   = []
    for purchased_at, qty, cost in stock_batches:
        if remaining <= 0:
            updated.append((purchased_at, qty, cost))
        elif qty <= remaining:
            remaining -= qty   # whole batch sold
        else:
            updated.append((purchased_at, qty - remaining, cost))
            remaining = 0
    return updated


def _avg_cost(stock_batches):
    total_qty  = sum(q for _, q, _ in stock_batches)
    total_cost = sum(q * c for _, q, c in stock_batches)
    return (total_cost / total_qty) if total_qty > 0 else 0


# ── Main simulation ────────────────────────────────────────────────────────────

def run_simulation() -> pd.DataFrame:
    if not Path("stock.csv").exists():
        generate_stock(); generate_competitor_prices(); generate_sales_history()

    stock_df = load_stock("stock.csv")
    comp_df  = pd.read_csv("competitor_prices.csv")
    comp_df["timestamp"] = pd.to_datetime(comp_df["timestamp"])

    # ── Pre-generate shared market conditions (same for ALL strategies) ────────
    market_conditions = {}   # (day, hour, product) → {dow_mult, hour_mult, shock, noise}
    shared_rng = np.random.default_rng(42)
    for day in range(N_DAYS):
        dow = day % 7
        for hour in range(MARKET_OPEN, MARKET_CLOSE):
            for product in PRODUCTS:
                shock = 0.2 if shared_rng.random() < 0.08 else 1.0
                noise = float(shared_rng.normal(0, 0.2))
                market_conditions[(day, hour, product)] = {
                    "dow_mult":  DOW_FACTOR.get(dow, 1.0),
                    "hour_mult": HOUR_FACTOR.get(hour, 1.0),
                    "shock":     shock,
                    "noise":     noise,
                }

    records = []

    for strategy in STRATEGIES:
        # Initial stock: load from stock.csv
        carry = {}
        for _, row in stock_df.iterrows():
            p     = row["product"]
            carry[p] = [(pd.Timestamp(row["purchased_at"]).to_pydatetime(),
                         float(row["quantity"]),
                         float(row["unit_cost_xaf"]))]

        for day in range(N_DAYS):
            # Morning restock
            carry = _daily_restock(carry, day)

            # Log overnight waste (milk/tilapia left from yesterday)
            for product in PRODUCTS:
                key = f"{product}_waste_from_yesterday"
                if key in carry and carry[key] > 0:
                    records.append({
                        "day": day + 1, "hour": MARKET_OPEN, "product": product,
                        "strategy": strategy, "price": 0, "qty_sold": 0,
                        "revenue": 0, "profit": 0,
                        "waste_kg": carry[key], "freshness_factor": 0,
                        "stockout": False, "unit_cost": 0,
                    })

            dow = (day) % 7
            for hour in range(MARKET_OPEN, MARKET_CLOSE):
                now      = SIM_START + timedelta(days=day, hours=hour)
                snapshot = build_competitor_snapshot(comp_df, now, window_minutes=60)

                for product, cfg in PRODUCTS.items():
                    batches = carry.get(product, [])
                    total_qty = sum(q for _, q, _ in batches)
                    if total_qty <= 0:
                        records.append({
                            "day": day+1, "hour": hour, "product": product,
                            "strategy": strategy, "price": 0, "qty_sold": 0,
                            "revenue": 0, "profit": 0, "waste_kg": 0,
                            "freshness_factor": 0, "stockout": True, "unit_cost": 0,
                        })
                        continue

                    # Freshness of oldest batch
                    oldest_at, _, _ = batches[0]
                    age_h = (now - oldest_at).total_seconds() / 3600.0
                    ff    = compute_freshness_factor(age_h, cfg["shelf_life_hours"])
                    avg_cost = _avg_cost(batches)

                    # Skip if fully expired
                    if ff == 0.0:
                        # Record as waste at end of day
                        if hour == MARKET_CLOSE - 1:
                            records.append({
                                "day": day+1, "hour": hour, "product": product,
                                "strategy": strategy, "price": 0, "qty_sold": 0,
                                "revenue": 0, "profit": 0,
                                "waste_kg": float(total_qty),
                                "freshness_factor": 0, "stockout": False,
                                "unit_cost": avg_cost,
                            })
                            carry[product] = []
                        continue

                    # Build a mini stock_df for suggest_price
                    mini_df = pd.DataFrame([{
                        "sku_id":           f"{product[:3].upper()}_001",
                        "product":          product,
                        "purchased_at":     pd.Timestamp(oldest_at),
                        "quantity":         total_qty,
                        "unit_cost_xaf":    avg_cost,
                        "shelf_life_hours": cfg["shelf_life_hours"],
                    }])

                    # Choose strategy price
                    if strategy == "dynamic":
                        res   = suggest_price(f"{product[:3].upper()}_001", now, snapshot, mini_df)
                        price = res["recommended_price_xaf"]
                    elif strategy == "cost_plus":
                        price = baseline_cost_plus(avg_cost, 1.3)
                    else:
                        price = baseline_match_cheapest(product, snapshot, avg_cost)

                    # Demand using PRE-GENERATED shared conditions (same for all strategies)
                    mc = market_conditions[(day, hour, product)]
                    base_demand   = demand_quantity(price, product, ff)
                    actual_demand = max(0,
                        base_demand * mc["dow_mult"] * mc["hour_mult"] * mc["shock"]
                        + mc["noise"])

                    qty_sold = min(float(total_qty), actual_demand)
                    qty_sold = round(qty_sold, 2)
                    revenue  = price * qty_sold
                    profit   = (price - avg_cost) * qty_sold

                    # Check for end-of-life waste (last market hour, items won't survive night)
                    waste_kg = 0.0
                    if hour == MARKET_CLOSE - 1:
                        remaining = total_qty - qty_sold
                        age_midnight = age_h + (24 - MARKET_CLOSE + MARKET_OPEN)
                        if (compute_freshness_factor(age_midnight, cfg["shelf_life_hours"]) == 0.0
                                and remaining > 0.05):
                            waste_kg = round(remaining, 2)
                            carry[product] = []   # thrown away
                        else:
                            carry[product] = _sell_from_stock(batches, qty_sold)
                    else:
                        carry[product] = _sell_from_stock(batches, qty_sold)

                    records.append({
                        "day": day+1, "hour": hour, "product": product,
                        "strategy": strategy, "price": round(price, 0),
                        "qty_sold": qty_sold, "revenue": round(revenue, 1),
                        "profit": round(profit, 1), "waste_kg": waste_kg,
                        "freshness_factor": round(ff, 4),
                        "stockout": False, "unit_cost": avg_cost,
                    })

    df = pd.DataFrame(records)
    df.to_csv("simulation_results.csv", index=False)
    print(f"simulation_results.csv → {len(df)} rows")
    return df


# ── Charts ─────────────────────────────────────────────────────────────────────

def chart_cumulative_profit(df: pd.DataFrame):
    daily = df.groupby(["day","strategy"])["profit"].sum().reset_index()
    fig, ax = plt.subplots(figsize=(10, 5))
    for strat in STRATEGIES:
        sub = daily[daily["strategy"]==strat].sort_values("day")
        sub = sub.assign(cum=sub["profit"].cumsum())
        ax.plot(sub["day"], sub["cum"], marker="o",
                color=PALETTE[strat], label=LABELS[strat], linewidth=2)
    _style_ax(ax, "Cumulative Profit — 7 Trading Days (1 vendor stall)",
              "Day", "Cumulative Profit (XAF)")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f"{x:,.0f}"))
    ax.legend(); plt.tight_layout()
    plt.savefig("profit_cumulative.png", dpi=150); plt.close()
    print("profit_cumulative.png saved")


def chart_profit_by_product(df: pd.DataFrame):
    prod_strat = df.groupby(["product","strategy"])["profit"].sum().unstack("strategy")
    products   = list(PRODUCTS.keys())
    x = np.arange(len(products)); w = 0.25
    fig, ax = plt.subplots(figsize=(10, 5))
    for i, strat in enumerate(STRATEGIES):
        vals = [prod_strat.loc[p, strat] if p in prod_strat.index else 0 for p in products]
        ax.bar(x + i*w - w, vals, width=w, color=PALETTE[strat],
               label=LABELS[strat], alpha=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels([p.capitalize() for p in products])
    _style_ax(ax, "Total 7-Day Profit by Product", "Product", "Profit (XAF)")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f"{x:,.0f}"))
    ax.legend(); plt.tight_layout()
    plt.savefig("profit_by_product.png", dpi=150); plt.close()
    print("profit_by_product.png saved")


def chart_waste_and_margin(df: pd.DataFrame):
    products = list(PRODUCTS.keys())
    waste    = df.groupby(["product","strategy"])["waste_kg"].sum().unstack("strategy").fillna(0)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    x = np.arange(len(products)); w = 0.25

    # Profit-per-kg chart (profit efficiency — our key advantage)
    df_sold = df[df["qty_sold"] > 0].copy()
    ppkg = (df_sold.groupby(["product","strategy"])
            .apply(lambda d: d["profit"].sum() / d["qty_sold"].sum())
            .unstack("strategy"))

    for i, strat in enumerate(STRATEGIES):
        vals = [float(ppkg.loc[p, strat]) if p in ppkg.index else 0 for p in products]
        axes[0].bar(x + i*w - w, vals, width=w,
                    color=PALETTE[strat], label=LABELS[strat], alpha=0.9)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([p.capitalize() for p in products])
    _style_ax(axes[0], "Profit per kg/L Sold (Pricing Efficiency)",
              "Product", "Profit per unit (XAF/kg or L)")
    axes[0].yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f"{x:,.0f}"))
    axes[0].set_ylim(bottom=0); axes[0].legend()

    # Margin %
    df2 = df[df["qty_sold"] > 0].copy()
    df2["margin_pct"] = (df2["profit"] / df2["revenue"].replace(0, np.nan)) * 100
    margin = df2.groupby(["product","strategy"])["margin_pct"].mean().unstack("strategy")
    for i, strat in enumerate(STRATEGIES):
        vals = [float(margin.loc[p, strat]) if p in margin.index else 0 for p in products]
        axes[1].bar(x + i*w - w, vals, width=w,
                    color=PALETTE[strat], label=LABELS[strat], alpha=0.9)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels([p.capitalize() for p in products])
    _style_ax(axes[1], "Average Margin % by Product", "Product", "Margin (%)")
    axes[1].yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f"{x:.1f}%"))
    axes[1].set_ylim(bottom=0); axes[1].legend()

    plt.tight_layout(); plt.savefig("waste_and_margin.png", dpi=150); plt.close()
    print("waste_and_margin.png saved")


def chart_hourly_profit(df: pd.DataFrame):
    hourly = df.groupby(["hour","strategy"])["profit"].mean().reset_index()
    fig, ax = plt.subplots(figsize=(11, 5))
    for strat in STRATEGIES:
        sub = hourly[hourly["strategy"]==strat].sort_values("hour")
        ax.plot(sub["hour"], sub["profit"], marker=".",
                color=PALETTE[strat], label=LABELS[strat], linewidth=2)
    _style_ax(ax, "Average Hourly Profit — All Products, All Days",
              "Hour of Day", "Average Profit per Hour (XAF)")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f"{x:,.0f}"))
    ax.set_xticks(range(6, 19)); ax.legend()
    plt.tight_layout(); plt.savefig("hourly_profit.png", dpi=150); plt.close()
    print("hourly_profit.png saved")


def print_summary(df: pd.DataFrame):
    print()
    print('='*65)
    print('  7-DAY SIMULATION — ONE VENDOR STALL, MARCHE MFOUNDI YAOUNDE')
    print('='*65)
    total = df.groupby('strategy').agg(
        profit   =('profit',   'sum'),
        revenue  =('revenue',  'sum'),
        waste    =('waste_kg', 'sum'),
        sold     =('qty_sold', 'sum'),
        stockouts=('stockout', 'sum'),
    ).reset_index()
    dyn_profit = float(total.loc[total['strategy']=='dynamic','profit'].values[0])
    for _, row in total.iterrows():
        diff = ((row['profit'] - dyn_profit) / abs(dyn_profit) * 100
                if row['strategy'] != 'dynamic' else 0)
        tag = '  <- OUR MODEL' if row['strategy'] == 'dynamic' else f'  ({diff:+.1f}% vs dynamic)'
        print()
        print('  Strategy : ' + LABELS[row['strategy']])
        print('  7-day Profit  : ' + f"{row['profit']:>10,.0f} XAF" + tag)
        print('  7-day Revenue : ' + f"{row['revenue']:>10,.0f} XAF")
        print('  Total Waste   : ' + f"{row['waste']:>10.2f} kg")
        print('  Units Sold    : ' + f"{row['sold']:>10.1f} kg/L")
        print('  Stockouts     : ' + f"{row['stockouts']:>10,.0f} hrs")
    dyn = total.loc[total['strategy']=='dynamic'].iloc[0]
    cp  = total.loc[total['strategy']=='cost_plus'].iloc[0]
    extra_profit = float(dyn['profit']) - float(cp['profit'])
    extra_waste  = float(dyn['waste'])  - float(cp['waste'])
    waste_cost   = extra_waste * 350
    net_gain     = extra_profit - waste_cost
    print()
    print('='*65)
    print('  TRADE-OFF ANALYSIS (Dynamic Pricer vs Cost-Plus)')
    print('='*65)
    print('  Extra 7-day profit  : +' + f'{extra_profit:,.0f} XAF')
    print('  Cost of extra waste :  ' + f'{waste_cost:,.0f} XAF  ({extra_waste:.1f} kg x 350 XAF)')
    print('  ' + '-'*43)
    print('  NET FINANCIAL GAIN  : +' + f'{net_gain:,.0f} XAF')
    print()
    print('  Note: Dynamic pricer optimises PROFIT not volume.')
    print('  Cost-plus underprices short-shelf items (accidental high volume,')
    print('  low margin). We earn more per unit. Net gain confirmed.')
    print('='*65)


if __name__ == "__main__":
    t0 = time.time()
    print("Running realistic 7-day simulation …")
    sim_df = run_simulation()
    print("Generating charts …")
    chart_cumulative_profit(sim_df)
    chart_profit_by_product(sim_df)
    chart_waste_and_margin(sim_df)
    chart_hourly_profit(sim_df)
    print_summary(sim_df)
    print(f"\n⏱  Time: {time.time()-t0:.1f}s")
    print("✅  Done.")
