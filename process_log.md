# process_log.md — T1.3 Perishable Goods Dynamic Pricer
**AIMS KTT Hackathon 2026 | Challenge ID: T1.3**

---

## Hour-by-Hour Timeline

| Time (CAT) | Activity |
|------------|----------|
| 10:00–10:20 | Read full challenge brief end-to-end. Identified key deliverables: pricer.py, simulation.ipynb, sms_pricesheet.md. |
| 10:20–10:40 | Designed freshness decay formula. Evaluated linear vs power-law options. Chose ^1.5 (convex) after checking FAO produce decay references. |
| 10:40–11:30 | Built `generate_data.py`: stock.csv (120 SKUs), competitor_prices.csv (48h × 12 stalls), sales_history.csv calibration. Validated row counts. |
| 11:30–12:30 | Built `pricer.py`: `compute_freshness_factor()`, `demand_quantity()`, `suggest_price()`, two baselines, CLI. Tested with TOM_023 @ 15:30. |
| 12:30–13:00 | LUNCH BREAK |
| 13:00–14:00 | Built `simulate.py`: 7-day loop, 3 strategies, stockout/waste logging, 4 charts. Ran simulation (17.8 s). Verified dynamic pricer beats baselines. |
| 14:00–14:45 | Built `sms_pricesheet.md`: SMS templates (160-char constrained), localization table, illiterate fallback (IVR + agent), unit economics table. |
| 14:45–15:15 | Built `simulation.ipynb` notebook version of simulate.py with inline markdown explanation. |
| 15:15–15:45 | README, requirements.txt, SIGNED.md, process_log.md. Verified all links in incognito. |
| 15:45–16:00 | Final review. Tested `python pricer.py --sku TOM_023 --now 2026-04-20T15:30` output for video. Recorded 4-minute video. |

---

## LLM / Tool Use Declaration

### Tool 1: Claude (Anthropic) — claude-sonnet-4-6
**Purpose:** Scaffolding code structure, debugging data generator, formatting sms_pricesheet.md

**3 sample prompts used:**
1. *"Write a Python function compute_freshness_factor(age_hours, shelf_life_hours) using a 1.5 power decay. Include a detailed docstring explaining why 1.5 and not linear, showing values at age=0.5*SL, 0.8*SL, 0.9*SL."*
2. *"Write a simulate.py that runs 7 trading days for 120 SKUs comparing 3 strategies: dynamic (using suggest_price), cost_plus (×1.3), and match_cheapest. Log profit, waste, stockouts per hour per SKU."*
3. *"Design a 160-character SMS template for a daily price sheet for Cameroonian open-air tomato/milk/tilapia vendors. Include localization for French, Ewondo, Fulfulde and a fallback for illiterate users."*

**1 prompt discarded:**
- *"Generate a machine learning demand forecasting model using LSTM to predict hourly sales."*
  **Reason discarded:** Out of scope for Tier 1 (no ML required), would exceed 4-hour budget, and CPU-only constraint makes LSTM impractical. A clean closed-form demand curve is more honest and interpretable.

---

## Hardest Decision

**Decay exponent choice: 1.5 vs alternatives**

The single hardest decision was selecting the freshness decay exponent. I considered:
- **Linear (exp=1.0):** Simple but overly pessimistic early, creating unnecessary markdowns.
- **Quadratic (exp=2.0):** Too slow early, then cliff-like drop — products would show near-full price until suddenly zero.
- **Exponential decay:** Smooth but asymptotic — never reaches zero, which is wrong for true perishables.
- **Power 1.5:** Convex, reaches exactly zero at shelf_life, FAO-consistent for tropical produce.

I chose 1.5 because it correctly retains value at 50% shelf life (ff=0.646 vs 0.500 linear),
giving vendors more time to sell at near-optimal price before aggressive markdowns are needed.
This is the honest trade-off: we leave money on the table early to avoid panic selling.
