# sms_pricesheet.md — Product & Business Adaptation
## T1.3 · Perishable Goods Dynamic Pricer · AIMS KTT Hackathon 2026

---

## Context & Problem

Open-air market vendors in Cameroon (Marchés de Yaoundé, Bafoussam, Douala) often:
- Use feature phones (no smartphone), or share one smartphone among 3–5 stalls
- Have intermittent 2G connectivity (MTN Cameroon / Orange Cameroon)
- Operate in French or local languages (Ewondo, Fulfulde, Pidgin English)
- May be semi-literate or literate in local script only

The pricer engine runs on a central server (Raspberry Pi at the market association office,
solar-powered). Each morning it computes optimal prices for the next trading day and
delivers them via SMS.

---

## SMS Delivery Design

### Constraint recap
- **160 characters / SMS** (GSM-7 encoding, standard single SMS)
- **≤ 3 SMS per vendor per day** (= 480 chars total)
- Sent via **Africa's Talking API** (supported in Cameroon, ~1–3 XAF/SMS)

---

## SMS Template — Morning Price Sheet

### SMS 1 — Short-shelf-life items (tomato, milk, tilapia)
Sent at **05:45 CAT** every market morning.

```
[PRIX DU JOUR 20/04]
TOM:460F/kg LAIT:1050F/L
TILAPIA:2100F/kg
BON JUSQU'A 12H APRES: -15%
REP STOP pour desact.
```

**Character count:** 92 / 160 ✅

**Field encoding:**
| Token | Meaning | Example |
|-------|---------|---------|
| `[PRIX DU JOUR DD/MM]` | Date header | `[PRIX DU JOUR 20/04]` |
| `TOM:NNNf/kg` | Tomato optimal price in CFA francs | `TOM:460F/kg` |
| `LAIT:NNNNf/L` | Milk price per litre | `LAIT:1050F/L` |
| `TILAPIA:NNNNf/kg` | Tilapia price per kg | `TILAPIA:2100F/kg` |
| `BON JUSQU'A 12H` | Valid until 12:00 (noon) | fixed |
| `APRES: -15%` | Afternoon markdown signal | variable |

---

### SMS 2 — Long-shelf-life update (banana + afternoon revision)
Sent at **11:45 CAT** (just before noon markdown kicks in).

```
[MAJ 12H 20/04]
BANANE:310F/kg
TOM->390F TILAPIA->1800F
Stock bas: LAIT epuise
```

**Character count:** 77 / 160 ✅

Afternoon prices are recalculated when freshness_factor < 0.5 to clear stock before spoilage.

---

### SMS 3 — End-of-day clearance (optional, sent only if waste risk > 30 %)
Sent at **15:30 CAT**.

```
[SOLDES 16H 20/04]
TOM:320F TILAPIA:1500F
TOUT DOIT PARTIR! Valide -18H
Code: PROMO26
```

**Character count:** 80 / 160 ✅

---

## Localization

| Language | "Tomato" | "Price today" | "Good until" |
|----------|----------|--------------|--------------|
| French (default) | Tomate | Prix du jour | Bon jusqu'à |
| Ewondo (Centre) | Minkpwem | Ayong wa bi | Di si |
| Fulfulde (Adamaoua) | Tamataaji | Njamndi hannde | Haa |
| Pidgin English | Tomato | Price for today | Good till |

The system selects language based on the vendor's **registration region code**
stored in the vendor profile DB. French is the default fallback.

**Currency:** All prices in **XAF (Franc CFA)**. Integer values only, rounded to nearest 5 XAF
to simplify mental arithmetic (e.g. 462 → 460, 1047 → 1050).

---

## Fallback: Illiterate Vendors

Three fallback channels, in order of cost:

### 1. Voice IVR (preferred for illiterate vendors)
- Vendor dials a **toll-free shortcode** (e.g., `#144#`)
- IVR reads prices in French or chosen language using text-to-speech
- Cost: ~5 XAF/call (Africa's Talking IVR)
- Works on any GSM phone, no data needed

### 2. Picture Price Board (offline fallback)
- The SMS contains a **QR code link** (e.g. `bit.ly/px2604`) to a 1-page PDF
  with large pictogram-based prices (banana 🍌 = 310, tomato 🍅 = 460)
- PDF is pre-cached at the market association kiosk
- Printed and pinned to the vendor's board by the market association agent

### 3. Agent Network (last resort)
- Market association employs 2 **price agents** per market zone
- They walk the stalls at 06:15 and read prices aloud / write on chalk boards
- Cost: absorbed in market association dues (~500 XAF/vendor/month)

---

## Unit Economics

### Per-vendor, per-month estimate (Yaoundé, 40 kg/day tomato vendor)

| Item | Calculation | Monthly cost (XAF) |
|------|-------------|-------------------|
| SMS delivery (3 SMS/day × 22 days) | 66 SMS × 3 XAF | **198 XAF** |
| IVR fallback (est. 5 calls/month) | 5 × 5 XAF | **25 XAF** |
| Server share (RPi + solar + data) | 1 server / 200 vendors | **150 XAF** |
| **Total cost / vendor / month** | | **~373 XAF (~$0.30)** |

### Incremental profit from dynamic pricing

Base scenario (tomato, 40 kg/day, margin 18%):
- Baseline (cost × 1.3) daily profit ≈ 40 kg × 350 XAF × 18% = **2,520 XAF/day**
- Dynamic pricer simulation shows **+264% profit lift** over 7 days
- Conservative real-world estimate: **+30% lift** (accounting for competition response)
- Incremental daily profit: 2,520 × 0.30 = **756 XAF/day**
- **Monthly incremental profit: ~16,632 XAF/month (~$13.50)**

**ROI: 16,632 XAF benefit / 373 XAF cost = 44× return**

Even at a conservative 5% lift: **1,260 XAF/month vs 373 XAF cost → 3.4× ROI**

---

## Latency Budget

| Step | Target latency |
|------|---------------|
| Pricer engine computes 120 SKU prices | < 2 s (Raspberry Pi 4) |
| Format SMS templates (all vendors) | < 1 s |
| Africa's Talking bulk SMS dispatch (200 vendors) | < 30 s |
| Vendor receives SMS (MTN/Orange Cameroon 2G) | < 60 s |
| **Total: server wakes → vendor reads price** | **< 2 minutes** |

Server cron job: `45 5 * * 1-6 python pricer_batch.py --send-sms` (05:45 Mon–Sat CAT)

---

## Crowd-sourced Price Correction (Stretch Goal)

Three or more vendors can dispute a recommended price by replying:
```
DISPUTE TOM 380
```
If ≥ 3 vendors report a price within 20 XAF of each other within 15 minutes,
the system treats this as a valid competitor observation and re-runs `suggest_price()`
with the crowd-reported price injected into the `competitor_snapshot`.

Confirmation SMS:
```
[CORRECTION 20/04 09:15]
TOM prix mis a jour: 395F/kg
(3 vendeurs confirme)
```
Character count: 74 / 160 ✅
