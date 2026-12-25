# Zepto Warehouse Intelligence & Control Tower — Complete Power BI Technical Package

> **Store:** NOD064S – NOD-Bajidpur (Noida) | **Author Role:** DH Shift Incharge Intern  
> **Project Title:** *Inventory Accuracy Improvement & Warehouse Process Optimisation | Zepto*  
> **Operating Mode:** **MODE A — Historical Internship Dataset** *(May 10 – Jun 30, 2026; no live WMS feed connected)*  
> **Native `.pbix` Status:** Authoring a binary `.pbix` requires Windows Power BI Desktop. Rather than fabricating a fake `.pbix`, this package delivers **all cleaned Star-Schema CSV tables**, **reproducible Python ETL**, **Power Query (M)**, **documented DAX measures**, **Data Quality Audit**, **6-page Interactive HTML Control Tower**, and **Mode B Real-Time Architecture**.

---

## 1. Phase 1 Validation Against Previously Documented Scope

| Previously Documented Figure | Validated Result from `ZEPTO_MASTER_ DATA_.xlsx` | Status & Analytical Nuance |
| :--- | :--- | :--- |
| **42,236 putaway records** | **`PUTWAY MASTER DATA` = exactly 42,236 rows** (`May 31–Jun 27`) | **CONFIRMED.** Note: `Jun 23–25` are absent from Master and `Jun 26` has `1,471` `Ongoing` rows that are `Done` in `Putway 18-30 Jun`. Unifying & deduplicating both yields the complete **31-day timeline (`May 31–Jun 30`)**. |
| **455 cycle-count records** | **`CYCLE COUNT DATA 18-30 June` = exactly 455 rows** | **CONFIRMED.** **408 valid rows + 47 blank/incomplete rows** (`null sku, bin, mrp`). All 455 rows are `FREE_CYCLE_COUNT` (exception-triggered audits, **not** random audits). |
| **Daily orders 1,284 – 1,519** | `Last 13 Days Matrics`: **1,284 (22 Jun) – 1,525 (28 Jun)**; raw `ORDER DATA` full days: **1,365 (22 Jun) – 1,608 (27 Jun)** | **CONFIRMED (with scope nuance).** Raw sheets include cancelled/RTO orders; `20 Jun` is a partial day (**585 rows** starting ~12:54 PM). |
| **Discrepancy reduction: 167 → 76 units (~54.5%)** | In `Putway 18-30 Jun`: **20 Jun = 167 units** (`8,756` received, **1.91%**) → **23 Jun = 76 units** (`7,123` received, **1.07%**) | **CONFIRMED (correlation, not proven causation).** Unit discrepancies dropped **-54.5%**, while received volume also dipped **-18.6%**, so the **discrepancy *rate* fell -44.0% relatively (`1.91% → 1.07%`)**. Crucially, **Jun 22–30 averaged 0.88% vs Jun 1–18 ~1.6–2.5%**. Do **not** attribute causality to a specific intervention without dated change-log evidence. |

---

## 2. Metrics Availability Matrix (Zero Fabrication Guarantee)

| KPI / Metric | Calculable from Source? | Exact Source Table / Column(s) | Notes & Assumptions |
| :--- | :---: | :--- | :--- |
| Total Orders / Status Mix | **YES** | `Fact_Orders[OrderKey]`, `[Status]` | Deduped by `Code` (29 duplicates removed). |
| `AT`, `APAT`, `APT`, `AHT`, `ADT` | **YES** | `Fact_Orders` time columns (seconds) | Excludes 8 invalid negative `AHT` rows (`InvalidAHT_Flag = 1`). |
| `U2O` (Units per Order) | **YES (Summary)** | `Fact_KPI_Daily_13d` / `Fact_KPI_Weekly_8w` | Pre-aggregated store metric (`4.70–5.17`). |
| `Outbound IPP` | **YES (Summary)** | `Fact_KPI_Daily_13d` / `Fact_KPI_Weekly_8w` | Pre-aggregated (`115–133`). |
| `FCC` (`Auto` / `Manual` / `Complete Manual`) | **YES (Summary)** | `Fact_KPI_Daily_13d` / `Fact_KPI_Weekly_8w` | Pre-aggregated percentage series. |
| `Defect Rate` / `DH` / `CAT` / `Stale Rotten` | **YES (Summary)** | `Fact_KPI_Daily_13d` / `Fact_KPI_Weekly_8w` | Pre-aggregated percentage series. |
| `Return Rate` / `# Return Orders` / `# RTO` | **YES** | `Fact_KPI_*` + `Fact_Orders[Status]=RETURN_TO_ORIGIN` | Daily order counts & summary counts. |
| `PAT (80th Percentile)` / `Packing Time` / `Handshake Time` | **PARTIAL** | 8-week tab has May 10–Jun 20; 13-day tab has `'-'`. | Computed directly from raw `Fact_Orders` for Jun 20–30! |
| Putaway Accuracy / Discrepancy / Excess / Pending | **YES** | `Fact_Putaway` | Note: `excessQty = 0` across all rows; `138` negative `RemainingQty` rows flagged `IsOverPutaway`. |
| Cycle Count Accuracy / IRA % (Exception Sample) | **YES** | `Fact_CycleCount` (`BookedQty` vs `ScannedQty`) | Label clearly as **Exception-Sample IRA** (not store-wide random IRA). |
| Inventory Ageing (Days Since Last Txn) | **PARTIAL** | `Fact_SKU_Health[LastTxnDate]` + `[EarliestLotExpiry]` | True *receipt-date* ageing requires lot-level FIFO ledger >18 days; expiry-based **FEFO** status IS supported! |
| ABC / XYZ Classification | **YES (Volume Proxy)** | `Fact_SKU_Health` (`SalesUnits_18d` + daily CV) | Uses **unit consumption** (MRP/cost missing on all 12k SKUs in inventory export). |
| Manpower / Productivity per Employee | **PARTIAL** | `Fact_Orders[PackerAnonID]` (43 packers) | Total shift headcount / attendance / payroll hours **NOT** in workbook. |
| Discrepancy Root-Cause Text | **NO** | Missing `ReasonCode` column | Cannot build a cause-text Pareto; Pareto is built by **SKU, Bin, and Vendor** instead! |

> **Abbreviation Check:** `AT` = Actual Delivery Time (total order-to-door seconds); `APAT` = Assign/Pre-Pick/Accept Time; `APT` = Picking/Packing Time; `AHT` = Handshake Time (packing-to-rider dispatch); `ADT` = Delivery/Transit Time; `U2O` = Units to Order; `IPP` = Items Picked per Person-hour (Verify store SOP formula internally!); `FCC` = Fresh/Fulfilment Quality Check (Verify store SOP formula internally!); `RTO` = Return to Origin.

---

## 3. Data Dictionary (Cleaned Star Schema CSVs in `cleaned_data/`)

| Table | Role | Key Column(s) | Grain |
| :--- | :--- | :--- | :--- |
| `Dim_Date` | Dimension | `Date` (PK) | 1 row per calendar day (May 10–Jul 4, 2026) |
| `Dim_Shift` | Dimension | `ShiftKey` (PK) | 1 row per derived shift band (`06–14`, `14–22`, `22–06`, `Unknown`) |
| `Dim_SKU` | Dimension | `SkuCode` (PK) | 1 row per unique SKU |
| `Dim_Bin` | Dimension | `Bin` (PK) | 1 row per unique bin + `IsSellableZone` flag |
| `Dim_Vendor` | Dimension | `VendorName` (PK) | 1 row per inbound hub/vendor + `ChannelType` |
| `Fact_Orders` | Fact | `OrderKey`, FK: `OrderDate`, `ShiftKey` | 1 row per unique order (PII scrubbed!) |
| `Fact_Putaway` | Fact | FK: `GrnDate`, `ShiftKey`, `SkuCode`, `VendorName` | 1 row per deduplicated GRN × SKU × Lot line |
| `Fact_CycleCount` | Fact | FK: `CountDate`, `ShiftKey`, `SkuCode`, `Bin` | 1 row per cycle count subtask |
| `Fact_Inventory` | Fact | FK: `SnapshotDate`, `SkuCode`, `Bin` | 1 row per snapshot date × bin × SKU × bucket (`28-JUN` excluded) |
| `Fact_Txn_Daily_Summary` | Fact | FK: `TxnDate`, `ShiftKey` | 1 row per day × shift × flow × txn type |
| `Fact_SKU_Health` | Fact/Agg | `SkuCode` (PK/FK) | 1 row per SKU (18d sales velocity, ABC/XYZ, FEFO, dead stock) |
| `Fact_KPI_Daily_13d` | Fact (Unpiv) | `PeriodLabel`, `Metric` | Unpivoted store daily KPI sheet |
| `Fact_KPI_Weekly_8w` | Fact (Unpiv) | `PeriodLabel`, `Metric` | Unpivoted store 8-week KPI sheet |
| `Fact_Exceptions` | Alert Table | `IssueCategory`, `Entity` | Rule-based exceptions for Page 6 Action Centre |

---

## 4. Power BI Star-Schema Relationships

```mermaid
erDiagram
    Dim_Date ||--o{ Fact_Orders : "Date -> OrderDate"
    Dim_Date ||--o{ Fact_Putaway : "Date -> GrnDate"
    Dim_Date ||--o{ Fact_CycleCount : "Date -> CountDate"
    Dim_Date ||--o{ Fact_Inventory : "Date -> SnapshotDate"
    Dim_Date ||--o{ Fact_Txn_Daily_Summary : "Date -> TxnDate"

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

All relationships are **Single-direction (`1:*`)** from Dimensions → Facts (except `Dim_SKU 1:1 Fact_SKU_Health`), preventing ambiguous paths and circular filters.

---

## 5. Complete DAX Measure Library (`_Measures` Table)

```dax
// ── PUTAWAY & INBOUND ──
Total Received Qty = SUM(Fact_Putaway[ReceivedQty])
Total Putaway Qty = SUM(Fact_Putaway[PutawayQty])
Total Discrepancy Qty = SUM(Fact_Putaway[DiscrepancyQty])
Total Excess Qty = SUM(Fact_Putaway[ExcessQty])
Total Remaining Qty = SUM(Fact_Putaway[RemainingQty])
Pending Putaway Qty = CALCULATE(SUM(Fact_Putaway[RemainingQty]), Fact_Putaway[Status] <> "Done", Fact_Putaway[RemainingQty] > 0)
Discrepancy Rate % = DIVIDE([Total Discrepancy Qty], [Total Received Qty], 0)
Putaway Accuracy % = 1 - [Discrepancy Rate %]
Putaway Completion % = DIVIDE(CALCULATE(COUNTROWS(Fact_Putaway), Fact_Putaway[Status] = "Done"), COUNTROWS(Fact_Putaway), 0)

// ── INVENTORY & CYCLE COUNT ──
Total Units = SUM(Fact_Inventory[TotalQty])
Sellable Units = CALCULATE([Total Units], Fact_Inventory[IsSellableZone] = 1)
Sellable Good % = DIVIDE(CALCULATE([Sellable Units], Fact_Inventory[InventoryBucket] = "Good"), [Sellable Units], 0)
Raw Bad % = DIVIDE(CALCULATE([Total Units], Fact_Inventory[InventoryBucket] = "Bad"), [Total Units], 0)

CC Booked Qty = CALCULATE(SUM(Fact_CycleCount[BookedQty]), Fact_CycleCount[IsIncompleteRecord] = 0)
CC Scanned Qty = CALCULATE(SUM(Fact_CycleCount[ScannedQty]), Fact_CycleCount[IsIncompleteRecord] = 0)
CC Abs Variance = CALCULATE(SUM(Fact_CycleCount[AbsVarianceQty]), Fact_CycleCount[IsIncompleteRecord] = 0)
CC Net Variance = [CC Scanned Qty] - [CC Booked Qty]
CC Exact Match % = DIVIDE(CALCULATE(COUNTROWS(Fact_CycleCount), Fact_CycleCount[IsIncompleteRecord] = 0, Fact_CycleCount[IsExactMatch] = 1), CALCULATE(COUNTROWS(Fact_CycleCount), Fact_CycleCount[IsIncompleteRecord] = 0), 0)
Inventory Accuracy % (Sample) = MAX(0, 1 - DIVIDE([CC Abs Variance], [CC Booked Qty], 0))
CC MRP Exposure (₹) = CALCULATE(SUM(Fact_CycleCount[MRP_AbsExposure]), Fact_CycleCount[IsIncompleteRecord] = 0)

// ── ORDER FULFILMENT & PRODUCTIVITY ──
Total Orders = COUNTROWS(Fact_Orders)
Delivered Orders = CALCULATE([Total Orders], Fact_Orders[Status] = "DELIVERED")
Return Rate % = DIVIDE(CALCULATE([Total Orders], Fact_Orders[Status] = "RETURN_TO_ORIGIN"), [Total Orders], 0)
Cancel Rate % = DIVIDE(CALCULATE([Total Orders], Fact_Orders[Status] = "CANCELLED"), [Total Orders], 0)
Avg AT (sec) = CALCULATE(AVERAGE(Fact_Orders[AT_Sec]), Fact_Orders[Status] = "DELIVERED")
Avg APAT (sec) = CALCULATE(AVERAGE(Fact_Orders[APAT_Sec]), Fact_Orders[Status] = "DELIVERED")
Avg APT (sec) = CALCULATE(AVERAGE(Fact_Orders[APT_Sec]), Fact_Orders[Status] = "DELIVERED")
Avg AHT (sec) = CALCULATE(AVERAGE(Fact_Orders[AHT_Sec]), Fact_Orders[Status] = "DELIVERED", Fact_Orders[InvalidAHT_Flag] = 0)
Avg ADT (sec) = CALCULATE(AVERAGE(Fact_Orders[ADT_Sec]), Fact_Orders[Status] = "DELIVERED")
PAT P80 (sec) = CALCULATE(PERCENTILE.INC(Fact_Orders[APAT_Sec], 0.80), Fact_Orders[Status] = "DELIVERED")
SLA 10-Min % = DIVIDE(CALCULATE(SUM(Fact_Orders[SLA_10Min_Flag]), Fact_Orders[Status] = "DELIVERED"), [Delivered Orders], 0)

// ── TIME INTELLIGENCE (DoD / Rolling / Running / Status) ──
Putaway Disc DoD =
VAR Cur = [Total Discrepancy Qty]
VAR Prev = CALCULATE([Total Discrepancy Qty], DATEADD(Dim_Date[Date], -1, DAY))
RETURN Cur - Prev

Putaway Disc 7D Rolling Avg =
AVERAGEX(DATESINPERIOD(Dim_Date[Date], MAX(Dim_Date[Date]), -7, DAY), [Total Discrepancy Qty])

Putaway Disc Running Total =
CALCULATE([Total Discrepancy Qty], FILTER(ALLSELECTED(Dim_Date[Date]), Dim_Date[Date] <= MAX(Dim_Date[Date])))

Putaway KPI Status =
SWITCH(TRUE(), [Discrepancy Rate %] <= 0.01, "Healthy", [Discrepancy Rate %] <= 0.02, "Warning", "Critical")

Latest Data Date = "Latest Txn Date: " & FORMAT(MAX(Fact_Orders[OrderDate]), "dd MMM yyyy")
Refresh Timestamp = "Last Refreshed: " & FORMAT(MAX(RefreshLog[Timestamp]), "dd MMM yyyy hh:mm AM/PM")
```

---

## 6. Real-Time Refresh Architecture (MODE A vs MODE B)

| Mode | Data Source | Latency | Infrastructure Needed |
| :--- | :--- | :--- | :--- |
| **MODE A (Active Now)** | Static cleaned CSVs from `ZEPTO_MASTER_ DATA_.xlsx` | Manual / on-file-drop | Power BI Desktop reading `cleaned_data/` folder; banner explicitly labels **Historical Snapshot**. |
| **MODE B — Tier 1** | SharePoint / OneDrive Folder (daily WMS CSV drops) | 8×/day (Pro) or 48×/day (Premium/Fabric) | Power Query `Folder.Contents` → Service Scheduled Refresh + failure alerts via Power Automate. |
| **MODE B — Tier 2** | Authorized WMS SQL/API → Fabric Lakehouse / PostgreSQL | Near-real-time (1–5 min) | On-Premises Data Gateway (if private DB), DirectQuery + Incremental Refresh, OAuth2 / Managed Identity, Auto Page Refresh (APR) every 5 min. |
| **MODE B — Tier 3** | WMS Webhook → Power Automate / Azure Event Hubs → Push Dataset | Sub-minute streaming | Live floor TV monitor for `SLA 10-Min %`, `AHT` spikes (>150s alert), and `Pending Putaway > 100`. |

---

## 7. Quick Power BI Desktop Setup Steps (10 Minutes)

1. Download `/home/antigravity/zepto_control_tower/cleaned_data/*.csv` to `C:\ZeptoControlTower\cleaned_data\`.
2. Open Power BI Desktop → **Get Data → Folder** (or Text/CSV for each table) → load all 13 CSVs.
3. Add a blank query `RefreshLog` with `= #table({"Timestamp"}, {{DateTime.LocalNow()}})`.
4. Mark `Dim_Date` as **Date Table** (`Date` column). Create the single-direction `1:*` relationships from Section 4.
5. Create an empty table `_Measures` and paste all DAX measures from Section 5 (use `DIVIDE`, `%` formatting, and Conditional Formatting rules: Green `≤1%` / Amber `1–2%` / Red `>2%`).
6. Apply Dark Navy/Charcoal canvas (`#0B1020`, card `#131B31`, purple `#8B5CF6`, electric blue `#38BDF8`, emerald `#10B981`, amber `#F59E0B`, coral `#EF4444`) across the **6 pages** matching the interactive Control Tower HTML app!
