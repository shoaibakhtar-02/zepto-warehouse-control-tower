# Inventory Accuracy Improvement & Warehouse Process Optimisation | Zepto

![Power BI](https://img.shields.io/badge/Power%20BI-Desktop%20%26%20Service-F2C811?logo=powerbi&logoColor=black)
![DAX](https://img.shields.io/badge/DAX-Star%20Schema%20Measures-8B5CF6)
![Power Query](https://img.shields.io/badge/Power%20Query-M%20%26%20ETL-10B981)
![Python](https://img.shields.io/badge/Python%203-XML%20Streaming%20ETL-38BDF8?logo=python&logoColor=white)
![Data Governance](https://img.shields.io/badge/PII-Anonymized%20%26%20Audited-success)

An enterprise-style, **6-page Power BI Warehouse Intelligence & Control Tower** built from real quick-commerce dark-store operational data collected during my **DH Shift Incharge Internship at Zepto Pvt. Ltd.** (May 10 – Jun 30, 2026).

> **Privacy & Governance Notice:** This repository contains **only anonymized, cleaned, portfolio-safe artifacts**. All customer names, associate emails/phone numbers, and raw order IDs present in the original operational exports were scrubbed and verified (`0` email addresses across all 14 CSVs). Operational data is labeled honestly as **MODE A — Historical Snapshot** (no live WMS API feed connected).

---

## Executive Snapshot (Verified Metrics)

| KPI | Verified Value | Operational Context |
| :--- | :---: | :--- |
| **Putaway Lines (Unified, 31d)** | **53,584** | Unified from 42,236 Master + 18–30 Jun sheet (`May 31 – Jun 30`) |
| **Putaway Accuracy / Discrepancy** | **98.52% / 1.48%** | `267,230` received · `267,489` putaway · `3,942` disc · `−259` over-putaway |
| **Orders (Jun 20–30, Deduplicated)** | **15,455** | `13,870` delivered · `29` duplicate order codes removed |
| **Avg Delivery Time (`AT`)** | **673.9s (11.2 min)** | `APT: 133.9s` · `AHT: 127.1s` · `ADT: 316.3s` · **10-min SLA: 56.8%** |
| **Sellable Floor Stock (30 Jun)** | **44,124 units** | **91.6% `Good` (`40,410`), `0` `Bad` on shelf** (vs raw `60,616` / `13.0%` Bad) |
| **Cycle Count Sample (`408` Valid)** | **7.35% Exact Match** | `1,628` booked vs `1,538` scanned · `1,230` abs var · `₹59,215` MRP* *(142 fresh=₹0)* |
| **Ledger Events (Jun 13–30)** | **433,988** | Non-overlapping union (`13,428` catalog SKUs · `4,392` zero-sale SKUs) |
| **Rule-Based Action Alerts** | **28** | `10` CRITICAL · `16` HIGH · `2` MEDIUM |

---

## 3 Standout Business Discoveries

1. **Evening Dispatch Handshake Bottleneck (8–9 PM):**  
   Morning peak (`09:00–10:59`, `2,375` orders) and evening peak (`20:00–21:59`, `2,251` orders) carry near-identical loads. Picking time rises modestly (`127s → 142s`), yet **Handshake Time (`AHT`) nearly doubles (`105s → 204s`, +93%)**, stretching delivery time from **`10.5 → 13.8 min`**. Reallocating 2 runners to dispatch staging during 7–10 PM targets `AHT ≤ 115s` (**+10–15 pts** potential 10-min SLA uplift).

2. **Night Shift Inbound Risk (2.4× Morning Discrepancy):**  
   Putaway discrepancy rate jumps from **`0.96%` (Morning 06–14)** and **`1.45%` (Evening 14–22)** to **`2.26%` (Night 22–06)** — driven heavily by fresh produce vendor `GZB-FRESH` (**`2.94%` rate, `1,974` units = 50.1% of all discrepancies** vs dry hub **`0.86%`**). Bringing Night Shift down to `1.0%` cuts **~1,196 discrepancy units/month (~30% store-wide reduction)**.

3. **Sellable vs. Quarantine Stock Distortion:**  
   Raw Jun 30 stock showed an alarming **`13.0% "Bad"`** (`7,851 / 60,616`). Separating 11 non-sellable zones (`LiquidationZone`, `Consummables`, `Print`, `ScrapZone`, `ExpiryZone`, `DamageZone`, `QualityZone`, `RTVZone`, etc.) revealed **`44,124` active sellable units with `91.6% Good` and `0.0% Bad` on pick shelves**.

> **Validated Trend Check (`167 → 76`):** Inside `Putway 18-30 Jun`, discrepancy units dropped from **`167` (`20 Jun`, `1.93%`) → `76` (`23 Jun`, `1.08%`)** — a **−54.5% unit drop** and **−44.0% relative rate drop** alongside −18.9% lower inbound volume. Reported transparently as *correlation* rather than proven single-cause intervention without a dated SOP change log.

---

## Dashboard Architecture (6 Interactive Pages)

| Page | Purpose | Key Visuals |
| :--- | :--- | :--- |
| **1. Executive Overview** | VP/Manager daily snapshot | 6-KPI Strip (`Card new`), 31-day Putaway Trend, Orders vs `AT`, Shift Discrepancy Bar, Critical Exceptions Table |
| **2. Inventory Intelligence** | Stock accuracy & bin hotspots | System vs Physical (`Booked vs Scanned`), **Aisle × Date Red Heatmap Matrix**, Top 10 SKUs & Bins, `IsSellableZone` toggle |
| **3. Putaway Analytics** | Inbound receiving & vendor control | 31-day Unified Putaway Trend, **Night vs Morning Shift Risk**, Vendor Scorecard, Top 10 Discrepancy SKUs |
| **4. Warehouse Productivity** | Speed, SLA & bottleneck diagnosis | **Hourly Bottleneck Curve (`AHT` spike 20–21h)**, Top 12 Anonymized Packers, 13-Day Store KPIs (`U2O`, `IPP`, `RTO`, `FCC`) |
| **5. SKU & Stock Health** | Catalog velocity & expiry risk | Velocity Mix, **ABC/XYZ Matrix Heatmap**, **FEFO Expiry Donut**, 18-Day Ledger Flow Chart, Fast-Moving `DoS` Table |
| **6. Root Cause & Action Centre** | Exception-driven management | Rule-based **28-alert table** with red/amber/blue severity badges, Alerts by Category, Data-linked Action Plan, Mode A/B roadmap |

*(Screenshots & PDF carousel export: add your exported `/screenshots/` PNGs and `Zepto_Control_Tower_Carousel.pdf` here!)*

---

## Star Schema Data Model

```mermaid
erDiagram
    Dim_Date ||--o{ Fact_Orders : "OrderDate"
    Dim_Date ||--o{ Fact_Putaway : "GrnDate"
    Dim_Date ||--o{ Fact_CycleCount : "CountDate"
    Dim_Date ||--o{ Fact_Inventory : "SnapshotDate"
    Dim_Date ||--o{ Fact_Txn_Daily_Summary : "TxnDate"

    Dim_Shift ||--o{ Fact_Orders : "ShiftKey"
    Dim_Shift ||--o{ Fact_Putaway : "ShiftKey"
    Dim_Shift ||--o{ Fact_CycleCount : "ShiftKey"
    Dim_Shift ||--o{ Fact_Txn_Daily_Summary : "ShiftKey"

    Dim_SKU ||--o{ Fact_Putaway : "SkuCode"
    Dim_SKU ||--o{ Fact_CycleCount : "SkuCode"
    Dim_SKU ||--o{ Fact_Inventory : "SkuCode"
    Dim_SKU ||--|| Fact_SKU_Health : "SkuCode"

    Dim_Bin ||--o{ Fact_Inventory : "Bin"
    Dim_Bin ||--o{ Fact_CycleCount : "Bin"
    Dim_Vendor ||--o{ Fact_Putaway : "VendorName"
```

*Disconnected Utility Tables (by design):* `Fact_KPI_Daily_13d`, `Fact_KPI_Weekly_8w`, `Fact_Exceptions`, and `RefreshLog` remain unlinked to prevent misleading cross-filtering on pre-aggregated or mixed-entity tables.

---

## Data Quality Audit & Cleaning Wins

The Python streaming-XML ETL ([`scripts/etl_build_star_schema.py`](scripts/etl_build_star_schema.py)) shrank a **108.0 MB / 34-sheet** raw workbook into **14 clean Star Schema CSVs (24.63 MB)**:

- Excluded duplicate **`28-JUN`** inventory snapshot (identical 14,989 rows / 56,314 units to `27-JUN`); flagged missing `24-JUN`.
- Unified overlapping Putaway tabs (`May 31–Jun 27` Master + `Jun 18–30`), resolving `1,471` stale `Ongoing` rows & missing `Jun 23–25`.
- Deduplicated overlapping Transaction Logs (`Jun 13–18` Master + `Jun 19–30` Full = `433,988` unique events) and normalized mixed Excel serial floats + ISO timestamps.
- Fixed **`182` malformed `PlacedAt` timestamps** missing `:SS` (e.g., `2026-06-22 23:26+05` → `23:26:00`), removed **`29` duplicate order IDs**, and flagged **`8` negative `AHT` values**.
- Flagged **`47` blank cycle-count header rows** (preventing false inflation of exact-match rate from `16.9% → 7.35%`) and **`142` Fresh Produce rows with `MRP = ₹0`**.
- Flagged **`13` historical cycle-count bins** (`26` rows) absent from Jun 23–30 inventory snapshots (zero-stock during snapshot window).

---

## Repository Structure

```text
zepto-warehouse-control-tower/
├── README.md                          # Project overview, insights & setup
├── zepto_control_tower_theme.json     # 1-click Power BI Dark Navy/Purple theme
├── cleaned_data/                      # 14 PII-anonymized Star Schema CSVs (24.6 MB)
│   ├── Dim_Date.csv, Dim_Shift.csv, Dim_SKU.csv, Dim_Bin.csv, Dim_Vendor.csv
│   ├── Fact_Orders.csv, Fact_Putaway.csv, Fact_CycleCount.csv, Fact_Inventory.csv
│   └── Fact_SKU_Health.csv, Fact_Txn_Daily_Summary.csv, Fact_KPI_*.csv, Fact_Exceptions.csv
├── scripts/
│   └── etl_build_star_schema.py       # Reproducible streaming-XML ETL pipeline
├── docs/
│   └── POWER_BI_BUILD_PACKAGE.md      # Data Dictionary, DAX Library & Mode A/B Guide
└── screenshots/                       # (Add exported Power BI PNGs / PDF carousel)
```

---

## How to Run Locally in Power BI Desktop

1. Download or clone this repository to `C:\ZeptoControlTower\`.
2. Open **Power BI Desktop** → **Home → Get Data → Text/CSV** → load all 14 CSVs from `cleaned_data\`.
3. Add a blank query `RefreshLog` with `= #table(type table [Timestamp = datetime], {{DateTime.LocalNow()}})`.
4. Mark **`Dim_Date[Date]`** as Date Table and wire the 16 relationships from the ER diagram above (`1:*`, Single direction).
5. Apply **`View → Themes → Browse for themes → zepto_control_tower_theme.json`**.
6. Copy the DAX measures from [`docs/POWER_BI_BUILD_PACKAGE.md`](docs/POWER_BI_BUILD_PACKAGE.md) into a `_Measures` table.

---

## Real-Time Refresh Roadmap (`MODE A → MODE B`)

- **MODE A (Current):** Historical snapshot (`May 10 – Jun 30, 2026`) with explicit `Refresh Banner` showing Latest Txn Date + Refresh Timestamp.
- **MODE B — Tier 1 (Scheduled):** Point Power Query to a SharePoint/OneDrive Folder → **Combine Files** → Power BI Service Scheduled Refresh (8×/day Pro, 48×/day Fabric/Premium).
- **MODE B — Tier 2/3 (Near-Real-Time):** Authorized WMS SQL/API → Fabric Lakehouse/PostgreSQL DirectQuery (or Event Hubs → Power BI Push Dataset) for live floor-TV alerts (`AHT > 150s`, `Pending Putaway > 100`).

---

## License & Attribution

Created as a portfolio demonstration of supply-chain analytics, Power BI architecture, DAX modeling, and warehouse process optimisation based on internship learnings at Zepto Pvt. Ltd. *(NOD064S — anonymized).* Not an official Zepto publication.
