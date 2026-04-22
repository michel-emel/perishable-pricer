# T1.3 · Perishable Goods Dynamic Pricer
**AIMS KTT Fellowship Hackathon 2026**

> Recommend optimal prices for perishable goods (tomato, milk, tilapia, banana) by balancing
> freshness decay, competitor prices, and demand elasticity — then deliver daily prices to
> low-connectivity African market vendors via SMS.

---

## Quick Start (≤ 2 commands on free Colab CPU)

```bash
# 1. Install dependencies
pip install pandas numpy matplotlib

# 2a. Generate data + run pricer CLI
python pricer.py --sku TOM_023 --now 2026-04-20T15:30

# 2b. Run full 7-day simulation + charts (< 60 s on CPU)
python simulate.py
```

---

## Repository Structure

```
├── generate_data.py        Reproducible synthetic data generator
├── pricer.py               Core pricing engine + CLI  ← evaluators: start here
├── simulate.py             7-day simulation vs baselines
├── simulation.ipynb        Jupyter notebook with all charts
├── sms_pricesheet.md       Product & Business artifact (SMS delivery design)
├── process_log.md          Hour-by-hour timeline + LLM tool declarations
├── SIGNED.md               Honor code
├── stock.csv               120 SKUs (auto-generated)
├── competitor_prices.csv   48h × 12 stalls (auto-generated)
├── sales_history.csv       Calibration data (auto-generated)
└── requirements.txt        Dependencies
```

---

## Algorithm: `suggest_price(sku, now, competitor_snapshot)`

**4-step pipeline:**

1. **Freshness** — `ff = max(0, 1 − (age/SL)^1.5)`
   Uses a 1.5-power convex decay (not linear) because tropical produce retains
   quality longer early, then decays rapidly. At `age = 0.5 × SL`: ff = 0.646 vs 0.500 linear.

2. **Unconstrained optimum** — `p* = p_ref/α + unit_cost`
   Closed-form solution of `d(profit)/dp = 0` for exponential demand curve
   `Q(p) = Q0 · exp(-α(p-p_ref)/p_ref) · ff`.

3. **Freshness blend** — `p_blended = ff · p* + (1-ff) · comp_min`
   Fresh items chase profit-maximum; stale items undercut cheapest competitor
   to ensure clearance before spoilage.

4. **Hard floor** — `final = max(p_blended, unit_cost × 1.05)`
   Ensures we never sell below cost + 5% minimum margin. Enforces monotone
   price decrease as freshness declines.

---

## Simulation Results (7 days, 120 SKUs, 4 products)

| Strategy | Total Profit (XAF) | vs Dynamic |
|----------|-------------------|-----------|
| **Dynamic Pricer (ours)** | **14,583,132** | — |
| Naïve Cost × 1.3 | 4,000,246 | −72.6% |
| Match Cheapest Competitor | 2,928,367 | −79.9% |

Charts generated: `profit_cumulative.png`, `profit_by_product.png`,
`waste_and_margin.png`, `hourly_profit.png`

---

## Product & Business (SMS Delivery)

See `sms_pricesheet.md` for full design. Summary:
- **3 SMS/day** to vendor's feature phone (160 chars each)
- Languages: French (default), Ewondo, Fulfulde, Pidgin English
- Illiterate fallback: voice IVR shortcode or agent network
- Cost: ~373 XAF/vendor/month (~$0.30)
- Conservative ROI: **3.4× to 44×** incremental profit vs cost

---

## Requirements

```
pandas>=1.5
numpy>=1.23
matplotlib>=3.6
```

Install: `pip install pandas numpy matplotlib`

No GPU, no cloud services required.

---

## License
MIT

## Contact
Challenge: T1.3 | AIMS KTT Hackathon 2026
