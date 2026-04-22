"""
app.py — Professional Web Demo
T1.3 · Perishable Goods Dynamic Pricer
AIMS KTT Fellowship Hackathon 2026
"""

from datetime import datetime, timedelta
from pathlib import Path
import gradio as gr
import pandas as pd

if not Path("stock.csv").exists():
    import generate_data

from pricer import (
    PRODUCTS, compute_freshness_factor,
    suggest_price, baseline_cost_plus,
    load_stock, build_competitor_snapshot,
)

STOCK_DF = load_stock("stock.csv")
COMP_DF  = pd.read_csv("competitor_prices.csv")
COMP_DF["timestamp"] = pd.to_datetime(COMP_DF["timestamp"])

LANGS = {
    "Français 🇫🇷": {
        "tom":"TOM", "mlk":"LAIT", "til":"TILAPIA", "ban":"BANANE",
        "hdr":"PRIX DU JOUR", "valid":"Valable jusqu'à 12h | Après: -15%",
        "stop":"Rép. STOP pour se désabonner",
        "unit_kg":"F/kg", "unit_l":"F/L",
        "clearance":"SOLDES SOIR - Tout doit partir!",
    },
    "English 🇬🇧": {
        "tom":"TOM", "mlk":"MILK", "til":"TILAPIA", "ban":"BANANA",
        "hdr":"TODAY'S PRICES", "valid":"Valid until 12pm | After: -15%",
        "stop":"Reply STOP to unsubscribe",
        "unit_kg":"F/kg", "unit_l":"F/L",
        "clearance":"EVENING CLEARANCE - Must sell all!",
    },
}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=DM+Sans:opsz,wght@9..40,300;9..40,400;9..40,500;9..40,600&family=JetBrains+Mono:wght@400;500&display=swap');

/* ── Base reset ── */
*, *::before, *::after { box-sizing: border-box; }

body, .gradio-container {
    background: #F8F5F0 !important;
    font-family: 'DM Sans', sans-serif !important;
    color: #222 !important;
}

.gradio-container { max-width: 1080px !important; margin: 0 auto !important; padding: 20px !important; }

/* ── Page background ── */
.main, .contain, .gap, .panel, .tabitem, .tab-content,
.gradio-container > .contain, .gradio-container > .main {
    background: #F8F5F0 !important;
}

/* ── Header ── */
.app-header {
    background: linear-gradient(135deg, #7a1212 0%, #3d0808 100%);
    border-radius: 20px;
    padding: 40px 48px;
    margin-bottom: 28px;
    position: relative;
    overflow: hidden;
}
.app-header::after {
    content: '';
    position: absolute;
    width: 320px; height: 320px;
    background: rgba(255,255,255,0.04);
    border-radius: 50%;
    top: -80px; right: -80px;
    pointer-events: none;
}
.badge {
    display: inline-block;
    background: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.2);
    color: rgba(255,255,255,0.85);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 2.5px;
    text-transform: uppercase;
    padding: 5px 14px;
    border-radius: 30px;
    margin-bottom: 14px;
}
.htitle {
    font-family: 'DM Serif Display', serif;
    color: white;
    font-size: 2.2em;
    line-height: 1.2;
    margin-bottom: 10px;
}
.hsub {
    color: rgba(255,255,255,0.65);
    font-size: 0.88em;
    font-weight: 300;
    line-height: 1.6;
}

/* ══════════════════════════════════════════════
   INPUT FIXES — scoped tightly to form controls
   NEVER apply background/color to .block broadly
   ══════════════════════════════════════════════ */

/* White background + dark text on all real inputs */
.gradio-container input[type="text"],
.gradio-container input[type="number"],
.gradio-container input[type="search"],
.gradio-container input:not([type="range"]):not([type="checkbox"]):not([type="radio"]),
.gradio-container textarea,
.gradio-container select {
    background: #ffffff !important;
    color: #1a1a1a !important;
    -webkit-text-fill-color: #1a1a1a !important;
    border: 1.5px solid #E8E0D5 !important;
    border-radius: 8px !important;
}

/* Slider accent */
input[type="range"] { accent-color: #7a1212 !important; }

/* Dropdown container backgrounds */
.gradio-container .wrap input,
.gradio-container .wrap-inner input,
.gradio-container .secondary-wrap input {
    background: #ffffff !important;
    color: #1a1a1a !important;
    -webkit-text-fill-color: #1a1a1a !important;
}

/* Dropdown list popup */
.gradio-container .options { background: #ffffff !important; border: 1px solid #E8E0D5 !important; }
.gradio-container .item    { color: #222 !important; background: transparent !important; }
.gradio-container .item:hover,
.gradio-container .item.selected { background: #FBF8F4 !important; color: #7a1212 !important; }

/* Form/block backgrounds — use neutral, NOT white, so HTML output areas don't fight */
.gradio-container .form,
.gradio-container .gr-form,
.gradio-container .gr-box,
.gradio-container [data-testid="block"] {
    background: transparent !important;
}

/* Labels */
.gradio-container label span,
.gradio-container .label-wrap span {
    color: #444 !important;
    font-size: 0.82em !important;
    font-weight: 600 !important;
    letter-spacing: 0.5px !important;
    text-transform: uppercase !important;
}

/* ── Tabs ── */
.tab-nav { border-bottom: 2px solid #EDE8E0 !important; background: white !important; border-radius: 12px 12px 0 0 !important; }
.tab-nav button {
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 500 !important;
    font-size: 0.88em !important;
    color: #888 !important;
    padding: 12px 22px !important;
    border-bottom: 3px solid transparent !important;
    background: transparent !important;
}
.tab-nav button.selected {
    color: #7a1212 !important;
    border-bottom: 3px solid #7a1212 !important;
    font-weight: 600 !important;
}

/* ── Buttons ── */
.gr-button-primary, button.primary, button[variant="primary"] {
    background: #7a1212 !important;
    border: none !important;
    color: white !important;
    border-radius: 10px !important;
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 600 !important;
    font-size: 0.9em !important;
    letter-spacing: 0.3px !important;
    padding: 12px 24px !important;
    transition: background 0.2s !important;
    width: 100% !important;
}
.gr-button-primary:hover { background: #5a0d0d !important; }

/* ══════════════════════════════════════════════
   OUTPUT CARD STYLES — explicit colors on every
   element so nothing inherits invisible values
   ══════════════════════════════════════════════ */

/* ── Cards ── */
.card {
    background: #ffffff !important;
    border-radius: 14px;
    padding: 28px;
    border: 1px solid #EDE8E0;
    box-shadow: 0 2px 16px rgba(0,0,0,0.04);
    margin-bottom: 16px;
    color: #222 !important;
}

/* ── Section labels ── */
.slbl {
    display: block;
    font-size: 0.68em;
    font-weight: 700;
    letter-spacing: 2px;
    text-transform: uppercase;
    color: #7a1212 !important;
    margin-bottom: 10px;
}

/* ── Fresh bar ── */
.fbar-wrap { background: #F0EBE3; border-radius: 6px; height: 8px; overflow: hidden; flex: 1; }
.fbar-fill { height: 100%; border-radius: 6px; }

/* ── Stat boxes ── */
.stats-row { display: grid; grid-template-columns: repeat(3,1fr); gap: 12px; margin: 16px 0; }
.stat { background: #FBF8F4 !important; border: 1px solid #EDE8E0; border-radius: 10px; padding: 16px; text-align: center; }
.snum { display: block !important; font-family: 'DM Serif Display', serif !important; font-size: 1.7em !important; color: #7a1212 !important; line-height: 1 !important; margin-bottom: 4px !important; }
.slbl2 { font-size: 0.72em !important; color: #777 !important; text-transform: uppercase !important; letter-spacing: 1px !important; font-weight: 500 !important; }

/* ── Table ── */
.tbl { width: 100%; border-collapse: collapse; font-size: 0.85em; }
.tbl th { padding: 10px 12px !important; text-align: left !important; background: #FBF8F4 !important; color: #444 !important; font-weight: 600 !important; font-size: 0.8em !important; text-transform: uppercase !important; letter-spacing: 0.5px !important; }
.tbl td { padding: 10px 12px !important; border-bottom: 1px solid #F0EBE3 !important; color: #333 !important; }
.tbl tr:last-child td { border-bottom: none !important; }
.tbl .win { color: #7a1212 !important; font-weight: 700 !important; font-family: 'JetBrains Mono', monospace !important; }
.tbl .num { font-family: 'JetBrains Mono', monospace !important; color: #555 !important; }

/* ── Code block ── */
.codebox {
    background: #f5f0eb !important;
    border: 1px solid #E8E0D5 !important;
    border-radius: 10px !important;
    padding: 16px 20px !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.78em !important;
    line-height: 1.9 !important;
    color: #2d2d2d !important;
    margin-top: 12px !important;
}
.codebox .kw  { color: #7a1212 !important; font-weight: 600 !important; }
.codebox .val { color: #166534 !important; font-weight: 600 !important; }
.codebox .cmt { color: #888 !important; font-style: italic !important; }

/* ── Phone ── */
.phone-outer { display: flex !important; justify-content: center !important; padding: 10px 0 20px !important; }
.phone { background: #111827 !important; border-radius: 40px !important; padding: 18px !important; width: 270px !important; box-shadow: 0 24px 64px rgba(0,0,0,0.35), inset 0 0 0 2px #374151 !important; }
.notch { background: #111827 !important; border-radius: 14px !important; height: 22px !important; width: 80px !important; margin: 0 auto 14px !important; border: 2px solid #1f2937 !important; }
.screen { background: #128c7e !important; border-radius: 22px !important; overflow: hidden !important; }
.chat-hdr { background: #075e54 !important; padding: 10px 14px !important; display: flex !important; align-items: center !important; gap: 10px !important; }
.avatar { width: 32px !important; height: 32px !important; background: #25d366 !important; border-radius: 50% !important; display: flex !important; align-items: center !important; justify-content: center !important; color: white !important; font-weight: 700 !important; font-size: 13px !important; flex-shrink: 0 !important; }
.cname { color: white !important; font-size: 13px !important; font-weight: 600 !important; font-family: 'DM Sans', sans-serif !important; }
.cstatus { color: #a7f3d0 !important; font-size: 10px !important; font-family: 'DM Sans', sans-serif !important; }
.chat-body { background: #ece5dd url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23d1c4b2' fill-opacity='0.15'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E") !important; padding: 12px !important; min-height: 160px !important; }
.bubble { background: #dcf8c6 !important; border-radius: 14px 14px 4px 14px !important; padding: 10px 12px !important; font-family: 'JetBrains Mono', monospace !important; font-size: 10.5px !important; line-height: 1.65 !important; color: #1a1a1a !important; white-space: pre-wrap !important; word-break: break-word !important; }
.btime { text-align: right !important; font-size: 9.5px !important; color: #075e54 !important; margin-top: 5px !important; font-family: 'DM Sans', sans-serif !important; }
.charcount { text-align: center !important; font-size: 0.8em !important; font-family: 'JetBrains Mono', monospace !important; margin-top: 8px !important; }

/* ── How it works steps ── */
.step { background: white !important; border-radius: 12px !important; padding: 20px 24px !important; border-left: 4px solid #7a1212 !important; margin-bottom: 12px !important; }
.stepn { font-family: 'DM Serif Display', serif !important; font-size: 1.5em !important; color: #7a1212 !important; margin-right: 8px !important; }
.stept { font-size: 0.95em !important; font-weight: 600 !important; color: #222 !important; }
.stepc { font-size: 0.83em !important; color: #555 !important; line-height: 1.65 !important; margin-top: 6px !important; }

/* ── Result placeholder ── */
.placeholder { text-align: center !important; padding: 60px 20px !important; color: #aaa !important; font-size: 0.9em !important; }

/* ── Prose paragraphs inside cards ── */
.card p, .card span:not(.slbl):not(.snum):not(.slbl2) { color: #444 !important; }
.card strong { color: #222 !important; }
.card code { color: #7a1212 !important; background: #f5f0eb !important; }

footer { display: none !important; }
"""


def calculate_price(product, unit_cost, hours_ago, language):
    purchased_at = datetime(2026, 4, 20, 6, 0) - timedelta(hours=float(hours_ago))
    demo_df = pd.DataFrame([{
        "sku_id": "DEMO_001", "product": product,
        "purchased_at": pd.Timestamp(purchased_at),
        "quantity": 50, "unit_cost_xaf": float(unit_cost),
        "shelf_life_hours": PRODUCTS[product]["shelf_life_hours"],
        "supplier": "Demo",
    }])
    now      = datetime(2026, 4, 20, 6, 0) + timedelta(hours=1)
    snapshot = build_competitor_snapshot(COMP_DF, now)
    result   = suggest_price("DEMO_001", now, snapshot, demo_df)

    ff       = result["freshness_factor"]
    price    = result["recommended_price_xaf"]
    floor    = result["price_floor_xaf"]
    p_star   = result["p_star_xaf"]
    comp_min = result["comp_min_xaf"]
    shelf    = result["shelf_life_hours"]
    cp_price = baseline_cost_plus(float(unit_cost))
    blend    = ff * p_star + (1 - ff) * comp_min

    if ff > 0.7:
        bar_color = "#22c55e"; icon = "🟢"; status = "Very Fresh — charging premium price"
    elif ff > 0.4:
        bar_color = "#f59e0b"; icon = "🟡"; status = "Moderately Fresh — balanced pricing"
    elif ff > 0.1:
        bar_color = "#ef4444"; icon = "🔴"; status = "Nearly Expired — clearance pricing"
    else:
        bar_color = "#9ca3af"; icon = "⚫"; status = "Expired — cannot be sold"

    bar_pct  = int(ff * 100)
    unit_lbl = "kg" if product != "milk" else "L"

    return f"""
<div class="card">
  <span class="slbl">Recommended Price</span>
  <div style="display:flex;align-items:baseline;gap:8px;margin-bottom:6px;">
    <span style="font-family:'DM Serif Display',serif;font-size:3em;color:#7a1212;line-height:1;">{price:,.0f}</span>
    <span style="font-size:1em;color:#aaa;font-weight:400;">XAF / {unit_lbl}</span>
  </div>
  <p style="font-size:0.84em;color:#666;margin-bottom:20px;">{icon} {status}</p>

  <span class="slbl">Freshness</span>
  <div style="display:flex;align-items:center;gap:12px;margin-bottom:6px;">
    <div class="fbar-wrap">
      <div class="fbar-fill" style="width:{bar_pct}%;background:{bar_color};"></div>
    </div>
    <span style="font-family:'JetBrains Mono',monospace;font-size:0.85em;color:#333;min-width:44px;">{ff:.1%}</span>
  </div>
  <p style="font-size:0.78em;color:#aaa;margin-bottom:22px;">{hours_ago:.0f} hours elapsed of {shelf:.0f}h shelf life</p>

  <span class="slbl">Price Comparison</span>
  <table class="tbl" style="margin-bottom:20px;">
    <tr>
      <td style="font-weight:700;color:#7a1212;">🏆 Our Dynamic Price</td>
      <td style="text-align:right;" class="win">{price:,.0f} XAF</td>
    </tr>
    <tr>
      <td style="color:#666;">Naïve Cost × 1.3</td>
      <td style="text-align:right;" class="num">{cp_price:,.0f} XAF</td>
    </tr>
    <tr>
      <td style="color:#666;">Cheapest Competitor</td>
      <td style="text-align:right;" class="num">{comp_min:,.0f} XAF</td>
    </tr>
    <tr>
      <td style="color:#666;">Minimum Floor (cost×1.05)</td>
      <td style="text-align:right;" class="num">{floor:,.0f} XAF</td>
    </tr>
  </table>

  <span class="slbl">Step-by-Step Calculation</span>
  <div class="codebox">
    <span class="cmt"># Step 1 — Freshness</span><br>
    ff = 1 − ({hours_ago:.0f}/{shelf:.0f})<span class="kw">^1.5</span> = <span class="val">{ff:.3f}</span><br><br>
    <span class="cmt"># Step 2 — Unconstrained optimum</span><br>
    p* = p_ref/α + cost = <span class="val">{p_star:,.0f} XAF</span><br><br>
    <span class="cmt"># Step 3 — Freshness blend</span><br>
    {ff:.2f}×{p_star:,.0f} + {1-ff:.2f}×{comp_min:,.0f} = <span class="val">{blend:,.0f} XAF</span><br><br>
    <span class="cmt"># Step 4 — Apply floor</span><br>
    max({blend:,.0f}, {floor:,.0f}) = <span class="val">{price:,.0f} XAF</span>
  </div>
</div>
"""


def run_simulation_tab():
    try:
        from simulate import (run_simulation, chart_cumulative_profit,
                              chart_profit_by_product, chart_waste_and_margin)
        sim_df = run_simulation()
        chart_cumulative_profit(sim_df)
        chart_profit_by_product(sim_df)
        chart_waste_and_margin(sim_df)

        total = sim_df.groupby("strategy")["profit"].sum()
        dyn   = total.get("dynamic", 0)
        cp    = total.get("cost_plus", 0)
        mc    = total.get("match_cheapest", 0)
        lcp   = (dyn - cp) / abs(cp) * 100 if cp else 0
        lmc   = (dyn - mc) / abs(mc) * 100 if mc else 0
        extra_w = (float(sim_df[sim_df["strategy"]=="dynamic"]["waste_kg"].sum())
                  - float(sim_df[sim_df["strategy"]=="cost_plus"]["waste_kg"].sum()))
        net     = (dyn - cp) - extra_w * 350

        return f"""
<div class="card">
  <span class="slbl">7-Day Results — Marché Mfoundi, Yaoundé (1 vendor stall)</span>
  <div class="stats-row">
    <div class="stat">
      <span class="snum">{dyn:,.0f}</span>
      <span class="slbl2">Dynamic Profit (XAF)</span>
    </div>
    <div class="stat">
      <span class="snum">+{lcp:.0f}%</span>
      <span class="slbl2">vs Cost-Plus</span>
    </div>
    <div class="stat">
      <span class="snum">+{net:,.0f}</span>
      <span class="slbl2">Net Gain (XAF)</span>
    </div>
  </div>

  <table class="tbl">
    <thead>
      <tr><th>Strategy</th><th style="text-align:right;">7-Day Profit</th><th style="text-align:right;">Difference</th></tr>
    </thead>
    <tbody>
      <tr style="background:#fff8f8;">
        <td style="font-weight:700;color:#7a1212;">🏆 Dynamic Pricer (ours)</td>
        <td style="text-align:right;" class="win">{dyn:,.0f} XAF</td>
        <td style="text-align:right;color:#22c55e;font-weight:600;">—</td>
      </tr>
      <tr>
        <td style="color:#555;">Naïve Cost × 1.3</td>
        <td style="text-align:right;" class="num">{cp:,.0f} XAF</td>
        <td style="text-align:right;color:#ef4444;font-weight:600;">−{lcp:.0f}%</td>
      </tr>
      <tr>
        <td style="color:#555;">Match Cheapest Competitor</td>
        <td style="text-align:right;" class="num">{mc:,.0f} XAF</td>
        <td style="text-align:right;color:#ef4444;font-weight:600;">−{lmc:.0f}%</td>
      </tr>
    </tbody>
  </table>

  <div style="background:#f0fdf4;border:1px solid #86efac;border-radius:10px;
              padding:14px 18px;margin-top:16px;font-size:0.84em;color:#166534;line-height:1.7;">
    ✅ After subtracting the cost of extra waste
    ({extra_w:.0f} kg × 350 XAF = {extra_w*350:,.0f} XAF),
    the <strong>net financial gain is +{net:,.0f} XAF</strong> over 7 days on one stall.
  </div>
</div>
""", "profit_cumulative.png", "profit_by_product.png", "waste_and_margin.png"

    except Exception as e:
        return f"<p style='color:red;padding:20px;'>Error: {e}</p>", None, None, None


def build_sms(language, sms_type, tom, mlk, til, ban):
    tmpl = LANGS[language]
    date = "22/04/2026"

    if "Morning" in sms_type:
        content = (f"[{tmpl['hdr']} {date}]\n"
                   f"{tmpl['tom']}: {tom:.0f}{tmpl['unit_kg']}\n"
                   f"{tmpl['mlk']}: {mlk:.0f}{tmpl['unit_l']}\n"
                   f"{tmpl['til']}: {til:.0f}{tmpl['unit_kg']}\n"
                   f"{tmpl['ban']}: {ban:.0f}{tmpl['unit_kg']}\n"
                   f"{tmpl['valid']}\n"
                   f"{tmpl['stop']}")
        t = "05:45"
    elif "Noon" in sms_type:
        content = (f"[UPDATE 12H {date}]\n"
                   f"{tmpl['tom']}: {tom*0.85:.0f}{tmpl['unit_kg']}\n"
                   f"{tmpl['til']}: {til*0.85:.0f}{tmpl['unit_kg']}\n"
                   f"{tmpl['ban']}: {ban:.0f}{tmpl['unit_kg']}\n"
                   f"Low stock: {tmpl['mlk']} sold out\n"
                   f"{tmpl['valid']}")
        t = "11:45"
    else:
        content = (f"[{tmpl['clearance']}]\n"
                   f"{tmpl['tom']}: {tom*0.70:.0f}{tmpl['unit_kg']}\n"
                   f"{tmpl['til']}: {til*0.70:.0f}{tmpl['unit_kg']}\n"
                   f"Valid until 18:00 only!\nCode: PROMO26")
        t = "15:30"

    chars   = len(content)
    ok_col  = "#16a34a" if chars <= 160 else "#dc2626"
    ok_icon = "✅" if chars <= 160 else "❌"
    lines   = content.replace("\n", "<br>")

    return f"""
<div class="phone-outer">
  <div class="phone">
    <div class="notch"></div>
    <div class="screen">
      <div class="chat-hdr">
        <div class="avatar">M</div>
        <div class="contact">
          <div class="cname">MarketPricer</div>
          <div class="cstatus">online</div>
        </div>
      </div>
      <div class="chat-body">
        <div class="bubble">{lines}</div>
        <div class="btime">{t} ✓✓</div>
      </div>
    </div>
    <div class="charcount" style="color:{ok_col};">{ok_icon} {chars}/160 chars</div>
  </div>
</div>

<div class="card">
  <span class="slbl">Daily SMS Schedule</span>
  <table class="tbl" style="margin-bottom:16px;">
    <thead><tr><th>#</th><th>Time</th><th>Purpose</th><th style="text-align:right;">Chars</th></tr></thead>
    <tbody>
      <tr><td style="font-weight:700;color:#7a1212;">SMS 1</td><td>05:45</td><td>Morning prices</td><td style="text-align:right;" class="num">~95/160</td></tr>
      <tr><td style="font-weight:700;color:#7a1212;">SMS 2</td><td>11:45</td><td>Noon markdown</td><td style="text-align:right;" class="num">~80/160</td></tr>
      <tr><td style="font-weight:700;color:#7a1212;">SMS 3</td><td>15:30</td><td>Evening clearance</td><td style="text-align:right;" class="num">~75/160</td></tr>
    </tbody>
  </table>
  <div class="stats-row">
    <div class="stat"><span class="snum">373</span><span class="slbl2">XAF / vendor / month</span></div>
    <div class="stat"><span class="snum">44×</span><span class="slbl2">Return on investment</span></div>
    <div class="stat"><span class="snum">2</span><span class="slbl2">Languages supported</span></div>
  </div>
</div>
"""


HOW = """
<div style="max-width:680px;margin:0 auto;">
  <div class="card">
    <span class="slbl">The Problem</span>
    <p style="font-size:0.88em;color:#555;line-height:1.75;">
      Open-air vendors in Cameroon lose <strong style="color:#7a1212;">20–40% of perishable goods to waste</strong>
      every week. They use one fixed formula — cost × 1.3 — regardless of freshness, time of day,
      or competitor prices. A tomato bought Monday still gets the same price Wednesday afternoon.
      Nobody buys it. It rots. The vendor loses money.
    </p>
  </div>

  <div class="step">
    <div style="display:flex;align-items:center;gap:6px;margin-bottom:8px;">
      <span class="stepn">01</span>
      <span class="stept">Measure Freshness</span>
    </div>
    <p class="stepc">
      <code style="background:#f5f0eb;padding:2px 8px;border-radius:4px;font-family:'JetBrains Mono',monospace;font-size:0.9em;">ff = max(0, 1 − (age / shelf_life)^1.5)</code><br><br>
      At half shelf life: power 1.5 gives <strong>0.646</strong> vs 0.500 for linear.
      Produce stays good longer early, then decays fast near expiry.
    </p>
  </div>

  <div class="step">
    <div style="display:flex;align-items:center;gap:6px;margin-bottom:8px;">
      <span class="stepn">02</span>
      <span class="stept">Find the Profit-Maximising Price</span>
    </div>
    <p class="stepc">
      <code style="background:#f5f0eb;padding:2px 8px;border-radius:4px;font-family:'JetBrains Mono',monospace;font-size:0.9em;">p* = p_ref / α + unit_cost</code><br><br>
      Closed-form solution from d(profit)/dp = 0 on the exponential demand curve.
    </p>
  </div>

  <div class="step">
    <div style="display:flex;align-items:center;gap:6px;margin-bottom:8px;">
      <span class="stepn">03</span>
      <span class="stept">Blend with Competitor Prices</span>
    </div>
    <p class="stepc">
      <code style="background:#f5f0eb;padding:2px 8px;border-radius:4px;font-family:'JetBrains Mono',monospace;font-size:0.9em;">price = ff × p* + (1−ff) × comp_min</code><br><br>
      Fresh → charge premium. Nearly expired → undercut cheapest competitor to guarantee a sale before waste.
    </p>
  </div>

  <div class="step">
    <div style="display:flex;align-items:center;gap:6px;margin-bottom:8px;">
      <span class="stepn">04</span>
      <span class="stept">Apply Minimum Floor</span>
    </div>
    <p class="stepc">
      <code style="background:#f5f0eb;padding:2px 8px;border-radius:4px;font-family:'JetBrains Mono',monospace;font-size:0.9em;">final = max(blended, unit_cost × 1.05)</code><br><br>
      Always recover at least 5% above cost. The price can never go below this floor.
    </p>
  </div>

  <div class="card" style="margin-top:4px;">
    <span class="slbl">Delivery — No Smartphone Needed</span>
    <div style="font-size:0.85em;color:#555;line-height:2.2;">
      🕔 <strong>05:45 every morning</strong> — system calculates prices automatically<br>
      📱 <strong>SMS sent</strong> to any basic feature phone (160 chars, 3 per day max)<br>
      📋 <strong>Vendor reads SMS</strong> and writes prices on their chalk board<br>
      🌍 <strong>Languages:</strong> French &amp; English | Fallback: voice IVR #144#<br>
      💰 <strong>Cost:</strong> 373 XAF/vendor/month | Extra profit: ~16,632 XAF | <strong>ROI: 44×</strong>
    </div>
  </div>
</div>
"""


with gr.Blocks(title="Perishable Goods Pricer — AIMS KTT 2026") as demo:

    gr.HTML("""
    <div class="app-header">
      <div class="badge">AIMS KTT FELLOWSHIP &nbsp;·&nbsp; HACKATHON 2026 &nbsp;·&nbsp; T1.3</div>
      <div class="htitle">🌿 Perishable Goods<br>Dynamic Pricer</div>
      <div class="hsub">
        Intelligent pricing for open-air market vendors &nbsp;·&nbsp;
        Marché Mfoundi, Yaoundé &nbsp;·&nbsp;
        Delivered via SMS to basic feature phones
      </div>
    </div>
    """)

    with gr.Tabs():

        with gr.Tab("🧮 Price Calculator"):
            gr.HTML("<p style='color:#888;font-size:0.85em;margin-bottom:16px;'>Enter product details to get the optimal selling price, freshness analysis, and step-by-step calculation.</p>")
            with gr.Row(equal_height=False):
                with gr.Column(scale=1, min_width=280):
                    prod = gr.Dropdown(["tomato","milk","tilapia","banana"], value="tomato", label="Product")
                    cost = gr.Slider(100, 3000, value=400, step=10, label="Unit Cost (XAF)")
                    age  = gr.Slider(0, 120, value=54, step=1, label="Hours Since Purchase")
                    lang = gr.Dropdown(list(LANGS.keys()), value="Français 🇫🇷", label="SMS Language")
                    btn1 = gr.Button("Calculate Optimal Price →", variant="primary", size="lg")
                with gr.Column(scale=2):
                    out1 = gr.HTML('<div class="placeholder">← Fill in the product details and click Calculate</div>')

            btn1.click(calculate_price, [prod, cost, age, lang], out1)
            for c in [prod, cost, age, lang]:
                c.change(calculate_price, [prod, cost, age, lang], out1)

        with gr.Tab("📈 7-Day Simulation"):
            gr.HTML("<p style='color:#888;font-size:0.85em;margin-bottom:16px;'>Compares our dynamic pricer against two baseline strategies over 7 trading days at Marché Mfoundi.</p>")
            btn2 = gr.Button("▶ Run 7-Day Simulation (~20 seconds)", variant="primary", size="lg")
            out2 = gr.HTML('<div class="placeholder">Click the button above to run the full simulation</div>')
            with gr.Row():
                c1 = gr.Image(label="Cumulative Profit", type="filepath")
                c2 = gr.Image(label="Profit by Product", type="filepath")
            c3 = gr.Image(label="Pricing Efficiency & Margin", type="filepath")
            btn2.click(run_simulation_tab, [], [out2, c1, c2, c3])

        with gr.Tab("📱 SMS Builder"):
            gr.HTML("<p style='color:#888;font-size:0.85em;margin-bottom:16px;'>Preview the daily SMS a vendor receives on their basic feature phone. Maximum 160 characters, 3 SMS per day.</p>")
            with gr.Row(equal_height=False):
                with gr.Column(scale=1, min_width=280):
                    s_lang = gr.Dropdown(list(LANGS.keys()), value="Français 🇫🇷", label="Language")
                    s_type = gr.Dropdown(
                        ["Morning Prices (05:45)", "Noon Update (11:45)", "Evening Clearance (15:30)"],
                        value="Morning Prices (05:45)", label="SMS Type"
                    )
                    s_tom = gr.Slider(300, 700,  value=460,  step=5,  label="Tomato (XAF/kg)")
                    s_mlk = gr.Slider(500, 1500, value=700,  step=5,  label="Milk (XAF/L)")
                    s_til = gr.Slider(1800,4000, value=2800, step=10, label="Tilapia (XAF/kg)")
                    s_ban = gr.Slider(150, 500,  value=260,  step=5,  label="Banana (XAF/kg)")
                    btn3  = gr.Button("Preview SMS →", variant="primary")
                with gr.Column(scale=2):
                    out3 = gr.HTML('<div class="placeholder">← Configure and click Preview SMS</div>')

            sms_ins = [s_lang, s_type, s_tom, s_mlk, s_til, s_ban]
            btn3.click(build_sms, sms_ins, out3)
            for c in sms_ins:
                c.change(build_sms, sms_ins, out3)

        with gr.Tab("📖 How It Works"):
            gr.HTML(HOW)

    gr.HTML("""
    <div style="text-align:center;padding:24px;color:#bbb;font-size:0.78em;
                border-top:1px solid #EDE8E0;margin-top:8px;font-family:'DM Sans',sans-serif;
                letter-spacing:0.5px;">
        AIMS KTT Fellowship Hackathon 2026 &nbsp;·&nbsp; T1.3 Perishable Goods Dynamic Pricer
        &nbsp;·&nbsp; CPU-only · No cloud required · Runs on Raspberry Pi
    </div>
    """)

if __name__ == "__main__":
    demo.launch(css=CSS)
