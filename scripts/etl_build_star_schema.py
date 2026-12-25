"""
Zepto Dark Store (NOD064S - NOD-Bajidpur) ETL Pipeline
Reads raw ZEPTO_MASTER_ DATA_.xlsx (34 sheets, 108 MB) via streaming XML,
cleans, deduplicates, anonymizes PII, validates data quality, and exports
a Star-Schema CSV package ready for Microsoft Power BI Desktop + Control Tower JSON.
"""
import zipfile, xml.etree.ElementTree as ET, datetime, csv, json, os, math
from collections import Counter, defaultdict

SRC = '/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/6e3bdecd-555f-4d13-9d91-3044d84f2949/scratch/zepto_master_data.xlsx'
OUT_DIR = '/home/antigravity/zepto_control_tower/cleaned_data'
JSON_OUT = '/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/6e3bdecd-555f-4d13-9d91-3044d84f2949/scratch/control_tower_data.json'

NON_SELLABLE_ZONES = {
    'Consummables','LiquidationZone','Print','ScrapZone','ExpiryZone',
    'DamageZone','QualityZone','RTVZone','RiderAssetZone','RTO','ReInventoryZone'
}

os.makedirs(OUT_DIR, exist_ok=True)

def col_idx(cell_ref):
    n = 0
    for c in cell_ref:
        if 'A' <= c <= 'Z': n = n*26 + (ord(c) - 64)
        else: break
    return n - 1

def to_float(v, d=0.0):
    if v is None or v == '': return d
    try: return float(v)
    except: return d

def parse_dt_and_date(val):
    if not val: return '', '', None
    s = str(val).strip()
    if len(s) >= 10 and s[4] == '-' and s[7] == '-':
        dt_clean = s.split('+')[0].split('Z')[0].replace('T', ' ').strip()
        if len(dt_clean) == 16:  # YYYY-MM-DD HH:MM missing seconds
            dt_clean = dt_clean + ':00'
        dt_part = dt_clean[:19]
        hr = int(dt_part[11:13]) if len(dt_part) >= 13 and dt_part[11:13].isdigit() else None
        return dt_part[:10], dt_part, hr
    try:
        f = float(s)
        if 40000 < f < 60000:
            dt = datetime.datetime(1899, 12, 30) + datetime.timedelta(days=f)
            return dt.strftime('%Y-%m-%d'), dt.strftime('%Y-%m-%d %H:%M:%S'), dt.hour
    except: pass
    return '', '', None

def shift_from_hour(hr):
    if hr is None: return 'Unknown'
    if 6 <= hr <= 13: return 'Morning (06-14)'
    if 14 <= hr <= 21: return 'Evening (14-22)'
    return 'Night (22-06)'

def write_csv(name, headers, rows):
    p = os.path.join(OUT_DIR, name)
    with open(p, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)
    print(f"  Wrote {name:30s}: {len(rows):7d} rows ({os.path.getsize(p)/1024:.1f} KB)")

print("Loading workbook index & shared strings...")
with zipfile.ZipFile(SRC) as z:
    ss = []
    for _, e in ET.iterparse(z.open('xl/sharedStrings.xml'), events=('end',)):
        if e.tag.endswith('}si'):
            ss.append(''.join(t.text or '' for t in e.iter() if t.tag.endswith('}t')))
            e.clear()
    wb = ET.fromstring(z.read('xl/workbook.xml'))
    ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    rmap = {r.attrib['Id']: r.attrib['Target'] for r in rels}
    sheets = {s.attrib['name']: rmap[s.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']] for s in wb.findall('.//m:sheet', ns)}

    def iter_sheet(sname):
        hdr = None
        for _, row in ET.iterparse(z.open('xl/' + sheets[sname]), events=('end',)):
            if row.tag.endswith('}row'):
                r = {}
                for c in row:
                    if not c.tag.endswith('}c'): continue
                    t = c.attrib.get('t',''); ref = c.attrib.get('r','')
                    v = None
                    for ch in c:
                        if ch.tag.endswith('}v') and ch.text is not None:
                            v = ss[int(ch.text)] if t=='s' else ('TRUE' if (t=='b' and ch.text=='1') else ('FALSE' if t=='b' else ch.text))
                        elif ch.tag.endswith('}is'):
                            v = ''.join(x.text or '' for x in ch.iter() if x.tag.endswith('}t'))
                    if v is not None: r[col_idx(ref)] = v
                if hdr is None:
                    hdr = [r.get(i, f'col_{i}') for i in range(max(r)+1)] if r else []
                elif r:
                    yield {hdr[i]: r.get(i,'') for i in range(len(hdr))}
                row.clear()

    # ── 1. DIM_SHIFT ──
    write_csv('Dim_Shift.csv',
        ['ShiftKey','ShiftName','TimeWindow','ShiftOrder'],
        [
            ['Morning (06-14)','Morning Shift','06:00–13:59',1],
            ['Evening (14-22)','Evening Shift','14:00–21:59',2],
            ['Night (22-06)','Night Shift','22:00–05:59',3],
            ['Unknown','Unknown / No Timestamp','N/A',4],
        ]
    )

    # ── 2. DIM_DATE (May 10 - Jul 4, 2026) ──
    d0 = datetime.date(2026, 5, 10)
    date_rows = []
    for i in range(56):
        dt = d0 + datetime.timedelta(days=i)
        date_rows.append([
            dt.isoformat(), dt.year, dt.month, dt.strftime('%b'),
            dt.day, dt.strftime('%a'), dt.weekday()+1,
            'Weekend' if dt.weekday() >= 5 else 'Weekday',
            dt.isocalendar()[1], f'W{dt.isocalendar()[1]}', dt.strftime('%d-%b')
        ])
    write_csv('Dim_Date.csv',
        ['Date','Year','MonthNum','MonthName','Day','DayName','DayOfWeek','DayType','ISOWeekNum','WeekLabel','DateLabel'],
        date_rows
    )

    # ── 3. FACT_ORDERS (anonymized Packer, dropped User, dedup by Code) ──
    packer_map = {}
    ord_seen = set()
    ord_rows = []
    ord_dup = 0
    for sn in sorted([k for k in sheets if k.startswith('ORDER DATA')]):
        for d in iter_sheet(sn):
            code = d.get('Code','').strip()
            if not code: continue
            if code in ord_seen:
                ord_dup += 1; continue
            ord_seen.add(code)
            pa_date, pa_ts, hr = parse_dt_and_date(d.get('Placed At',''))
            pk_raw = d.get('Packer','').strip('[] ').strip()
            if not pk_raw:
                pk_id = 'Unassigned'
            elif ',' in pk_raw:
                pk_id = 'Multi_Packer'
            else:
                if pk_raw not in packer_map:
                    packer_map[pk_raw] = f'Packer_{len(packer_map)+1:02d}'
                pk_id = packer_map[pk_raw]
            st = d.get('Status','').strip()
            at = d.get('AT',''); apat = d.get('APAT',''); apt = d.get('APT',''); aht = d.get('AHT',''); adt = d.get('ADT','')
            neg_aht = (aht != '' and to_float(aht) < 0)
            ord_rows.append([
                f'ORD_{len(ord_rows)+1:06d}', pa_date, pa_ts, hr if hr is not None else '',
                shift_from_hour(hr), st, pk_id, d.get('City','Noida'), d.get('Store Name','NOD-Bajidpur'),
                at if at != '' else '', apat if apat != '' else '', apt if apt != '' else '',
                aht if (aht != '' and not neg_aht) else '', adt if adt != '' else '',
                1 if (st=='DELIVERED' and at!='' and to_float(at)<=600) else 0,
                1 if neg_aht else 0,
                sn
            ])
    write_csv('Fact_Orders.csv',
        ['OrderKey','OrderDate','PlacedAt','OrderHour','ShiftKey','Status','PackerAnonID','City','StoreName',
         'AT_Sec','APAT_Sec','APT_Sec','AHT_Sec','ADT_Sec','SLA_10Min_Flag','InvalidAHT_Flag','SourceSheet'],
        ord_rows
    )
    print(f"    (Orders deduped: {ord_dup} duplicates removed; {len(packer_map)} unique packers anonymized)")

    # ── 4. FACT_PUTAWAY (Unified Master + 18-30 Jun, deduped by (grn, sku, lot) preferring Done) ──
    put_map = {} # key -> row dict
    put_raw_n = 0
    for sn in ['Putway 18-30 Jun', 'PUTWAY MASTER DATA']: # Putway 18-30 Jun first so Done overrides Ongoing
        for d in iter_sheet(sn):
            put_raw_n += 1
            grn = d.get('grnCode','').strip()
            sku = d.get('skuCode','').strip()
            lot = d.get('lotId','').strip()
            key = (grn, sku, lot, d.get('asnId','').strip(), d.get('receivedQty','').strip())
            if key in put_map:
                # keep Done over Ongoing
                if put_map[key]['status'] != 'Done' and d.get('status') == 'Done':
                    pass
                else:
                    continue
            dt, ts, hr = parse_dt_and_date(d.get('grnDate') or d.get('createdDate'))
            exp_dt, _, _ = parse_dt_and_date(d.get('lotExpiry'))
            rq = to_float(d.get('receivedQty'))
            pq = to_float(d.get('putawayQty'))
            rm = to_float(d.get('remainingQty'))
            dq = to_float(d.get('discrepancyQty'))
            eq = to_float(d.get('excessQty'))
            put_map[key] = {
                'grnCode': grn, 'grnDate': dt, 'grnTs': ts, 'shift': shift_from_hour(hr),
                'skuCode': sku, 'skuName': d.get('skuName',''), 'grammage': d.get('grammage',''),
                'lotId': lot, 'lotExpiry': exp_dt, 'lotMrp': d.get('lotMrp',''),
                'rec': rq, 'put': pq, 'rem': rm, 'disc': dq, 'exc': eq,
                'status': d.get('status',''), 'vendor': d.get('vendorName','').strip(),
                'over_flag': 1 if rm < 0 else 0, 'src': sn
            }
    put_rows = []
    sku_meta = {}
    vendor_set = set()
    for v in put_map.values():
        if v['skuCode'] and v['skuCode'] not in sku_meta:
            sku_meta[v['skuCode']] = {'name': v['skuName'], 'cat': 'Unknown', 'pack': v['grammage'], 'zone': ''}
        if v['vendor']: vendor_set.add(v['vendor'])
        put_rows.append([
            v['grnDate'], v['grnTs'], v['shift'], v['grnCode'], v['skuCode'], v['lotId'],
            v['lotExpiry'], v['lotMrp'], int(v['rec']), int(v['put']), int(v['rem']),
            int(v['disc']), int(v['exc']), v['status'], v['vendor'], v['over_flag'], v['src']
        ])
    put_rows.sort(key=lambda r: (r[0], r[3]))
    write_csv('Fact_Putaway.csv',
        ['GrnDate','GrnTimestamp','ShiftKey','GrnCode','SkuCode','LotId','LotExpiry','LotMrp',
         'ReceivedQty','PutawayQty','RemainingQty','DiscrepancyQty','ExcessQty','Status','VendorName',
         'IsOverPutaway','SourceSheet'],
        put_rows
    )
    print(f"    (Putaway unified: {put_raw_n} raw -> {len(put_rows)} unique lines)")

    # Dim_Vendor
    v_rows = []
    for vn in sorted(vendor_set):
        ch = 'Fresh' if 'FRESH' in vn.upper() else ('Cold' if 'COLD' in vn.upper() else 'Dry')
        city = 'Ghaziabad' if 'GZB' in vn.upper() else ('Faridabad' if 'FBD' in vn.upper() else ('Gurugram' if 'GUR' in vn.upper() else ('Noida' if 'NOIDA' in vn.upper() else ('Delhi' if 'DEL' in vn.upper() else 'Other'))))
        v_rows.append([vn, ch, city])
    write_csv('Dim_Vendor.csv', ['VendorName','ChannelType','SourceCity'], v_rows)

    # ── 5. FACT_CYCLECOUNT (all 455 rows, blank rows flagged) ──
    cc_rows = []
    for d in iter_sheet('CYCLE COUNT DATA 18-30 June'):
        sku = d.get('sku','').strip()
        bn = d.get('bin','').strip()
        c_dt, c_ts, hr = parse_dt_and_date(d.get('creationDate'))
        exp_dt, _, _ = parse_dt_and_date(d.get('expiryDate'))
        bk = to_float(d.get('bookedQuantity'))
        sc = to_float(d.get('scannedQty'))
        adj = to_float(d.get('adjustment'))
        mrp = to_float(d.get('mrp'))
        var = sc - bk
        incomplete = 1 if (not sku or not bn) else 0
        if sku and sku not in sku_meta:
            sku_meta[sku] = {'name': d.get('skuName',''), 'cat': 'Unknown', 'pack': d.get('formattedPackSize',''), 'zone': ''}
        cc_rows.append([
            c_dt, shift_from_hour(hr), d.get('taskId',''), d.get('subtaskId',''), sku,
            d.get('skuName',''), bn, d.get('lot',''), exp_dt, d.get('subtaskStatus',''),
            d.get('taskType',''), d.get('taskSubtype1',''),
            int(bk), int(sc), int(adj), int(var), int(abs(var)),
            round(mrp, 2), round(abs(var)*mrp, 2),
            1 if (var == 0 and not incomplete) else 0,
            1 if (mrp == 0 and not incomplete) else 0,
            incomplete
        ])
    write_csv('Fact_CycleCount.csv',
        ['CountDate','ShiftKey','TaskId','SubtaskId','SkuCode','SkuName','Bin','Lot','ExpiryDate',
         'SubtaskStatus','TaskType','TaskSubtype','BookedQty','ScannedQty','Adjustment',
         'VarianceQty','AbsVarianceQty','MRP','MRP_AbsExposure','IsExactMatch','IsZeroMRP','IsIncompleteRecord'],
        cc_rows
    )

    # ── 6. FACT_INVENTORY (exclude identical 28-JUN!) ──
    inv_rows = []
    bin_meta = {}
    jun30_stock = defaultdict(lambda: {'total':0,'good':0,'bad':0,'deep':0,'inprog':0,'sell_good':0,'bins':set(),'zone':'','cat':''})
    inv_date_map = {'23-JUN':'2026-06-23','25-JUN':'2026-06-25','26-JUN':'2026-06-26','27-JUN':'2026-06-27','29-JUN':'2026-06-29','30-JUN':'2026-06-30'}
    for sn in sorted([k for k in sheets if k.startswith('INVENTORY_BY_SKU_BIN_LPN_')]):
        if '28-JUN' in sn: continue
        tag = sn.replace('INVENTORY_BY_SKU_BIN_LPN_','')
        sdt = inv_date_map.get(tag, '')
        for d in iter_sheet(sn):
            bn = d.get('bin','').strip()
            zn = d.get('zone','').strip()
            fl = d.get('floorCode','').strip()
            sku = d.get('skuCode','').strip()
            cat = d.get('category','').strip()
            bkt = d.get('inventoryBucket','').strip()
            tq = to_float(d.get('totalQuantity'))
            fq = to_float(d.get('freeQuantity'))
            cq = to_float(d.get('committedQuantity'))
            sell = 0 if zn in NON_SELLABLE_ZONES else 1
            if sku:
                sku_meta[sku] = {'name': d.get('skuDescription',''), 'cat': cat or 'Unknown', 'pack': d.get('formattedPackSize',''), 'zone': zn}
            if bn:
                bin_meta[bn] = {'zone': zn, 'floor': fl, 'binType': d.get('binType',''), 'section': d.get('section',''), 'sell': sell}
            inv_rows.append([sdt, bn, zn, sell, fl, sku, cat, bkt, int(tq), int(fq), int(cq)])
            if sdt == '2026-06-30' and sku:
                s = jun30_stock[sku]
                s['total'] += tq; s['cat'] = cat; s['zone'] = zn
                if bn: s['bins'].add(bn)
                if bkt == 'Good':
                    s['good'] += tq
                    if sell: s['sell_good'] += tq
                elif bkt == 'Bad': s['bad'] += tq
                elif bkt == 'Deep': s['deep'] += tq
                elif bkt == 'InProgress': s['inprog'] += tq
    write_csv('Fact_Inventory.csv',
        ['SnapshotDate','Bin','Zone','IsSellableZone','FloorCode','SkuCode','Category','InventoryBucket','TotalQty','FreeQty','CommittedQty'],
        inv_rows
    )

    # ── 7. FACT_SKU_TXN_DAILY_SUMMARY (dedup Jun 13-18 from Master + Jun 19-30 full!) ──
    txn_agg = defaultdict(lambda: {'events':0,'qty':0.0})
    sku_sales_qty = defaultdict(float)
    sku_txn_cnt = defaultdict(int)
    sku_sales_daily = defaultdict(lambda: defaultdict(float)) # for XYZ coefficient of variation!
    sku_last_txn = {}
    txn_dedup_n = 0
    for sn, date_filter in [('SKU TRANSACTION LOG ', ('2026-06-13','2026-06-18')), ('SKU TRANSACTION LOG 19-30 Jun', ('2026-06-19','2026-06-30'))]:
        lo, hi = date_filter
        for d in iter_sheet(sn):
            dt, ts, hr = parse_dt_and_date(d.get('createdAt',''))
            if not dt or dt < lo or dt > hi: continue
            txn_dedup_n += 1
            tp = d.get('type','').strip() or 'Unknown'
            fl = d.get('flow','').strip() or 'Unknown'
            sh = shift_from_hour(hr)
            qty = to_float(d.get('transactionQty'))
            txn_agg[(dt, sh, fl, tp)]['events'] += 1
            txn_agg[(dt, sh, fl, tp)]['qty'] += qty
            sku = d.get('skuId','').strip()
            if sku:
                sku_txn_cnt[sku] += 1
                if dt > sku_last_txn.get(sku, ''): sku_last_txn[sku] = dt
                if tp == 'SALES':
                    sku_sales_qty[sku] += qty
                    sku_sales_daily[sku][dt] += qty
    txn_rows = [[k[0],k[1],k[2],k[3],v['events'],int(v['qty'])] for k,v in sorted(txn_agg.items())]
    write_csv('Fact_Txn_Daily_Summary.csv',
        ['TxnDate','ShiftKey','Flow','TxnType','EventCount','TotalQty'],
        txn_rows
    )
    print(f"    (Txn Ledger unified Jun 13-30 non-overlapping: {txn_dedup_n} events -> {len(txn_rows)} daily summary rows)")

    # ── 8. FACT_SKU_HEALTH (Velocity, ABC by consumption, XYZ by demand CV, Stock Ageing/Expiry, Dead Stock!) ──
    # Earliest putaway expiry per SKU (for FEFO monitoring)
    sku_min_exp = {}
    for v in put_map.values():
        sk, ex = v['skuCode'], v['lotExpiry']
        if sk and ex and ex.startswith('202'):
            if sk not in sku_min_exp or ex < sku_min_exp[sk]:
                sku_min_exp[sk] = ex

    all_skus = set(jun30_stock.keys()) | set(sku_sales_qty.keys())
    ranked_sales = sorted([(sk, sku_sales_qty.get(sk,0)) for sk in all_skus], key=lambda x: -x[1])
    total_sales = sum(x[1] for x in ranked_sales) or 1.0
    cum = 0.0
    abc_map = {}
    for sk, sq in ranked_sales:
        if sq == 0:
            abc_map[sk] = 'N' # Non-moving
        else:
            cum += sq
            pct = cum / total_sales
            abc_map[sk] = 'A' if pct <= 0.70 else ('B' if pct <= 0.90 else 'C')

    ref_date = datetime.date(2026, 6, 30)
    sku_health_rows = []
    vel_counts = Counter()
    abc_counts = Counter()
    fefo_counts = Counter()
    for sk in sorted(all_skus):
        st = jun30_stock.get(sk, {'total':0,'good':0,'bad':0,'deep':0,'inprog':0,'sell_good':0,'bins':set(),'zone':'','cat':''})
        meta = sku_meta.get(sk, {'name':'','cat':'Unknown','pack':'','zone':''})
        sq = sku_sales_qty.get(sk, 0.0)
        tc = sku_txn_cnt.get(sk, 0)
        abc = abc_map[sk]
        # 18-day velocity (Jun 13-30)
        daily_rate = sq / 18.0
        vel = 'Fast' if sq >= 50 else ('Medium' if sq >= 10 else ('Slow' if sq >= 1 else 'Non-Moving'))
        # XYZ via daily CV over 18 days
        if sq == 0:
            xyz = 'Z'
        else:
            vals = [sku_sales_daily[sk].get((datetime.date(2026,6,13)+datetime.timedelta(days=i)).isoformat(), 0.0) for i in range(18)]
            mean = sum(vals)/18.0
            sd = math.sqrt(sum((x-mean)**2 for x in vals)/18.0)
            cv = sd/mean if mean > 0 else 9.9
            xyz = 'X' if cv < 0.75 else ('Y' if cv < 1.5 else 'Z')
        dos = round(st['sell_good'] / daily_rate, 1) if daily_rate > 0 else (999.0 if st['sell_good'] > 0 else 0.0)
        dead_flag = 1 if (st['sell_good'] > 0 and sq == 0) else 0
        min_exp = sku_min_exp.get(sk, '')
        exp_days = ''
        fefo_status = 'No Expiry Data'
        if min_exp:
            try:
                ed = (datetime.date.fromisoformat(min_exp) - ref_date).days
                exp_days = ed
                fefo_status = 'Expired' if ed < 0 else ('Critical (0-7d)' if ed <= 7 else ('Watch (8-30d)' if ed <= 30 else 'Healthy (>30d)'))
            except: pass
        vel_counts[vel] += 1; abc_counts[abc] += 1; fefo_counts[fefo_status] += 1
        sku_health_rows.append([
            sk, meta['name'][:60], meta['cat'] or st['cat'], meta['pack'],
            int(st['total']), int(st['sell_good']), int(st['bad']), int(st['deep']),
            int(sq), round(daily_rate, 2), tc, sku_last_txn.get(sk,''),
            dos, vel, abc, xyz, f'{abc}{xyz}', dead_flag, min_exp, exp_days, fefo_status
        ])
    write_csv('Fact_SKU_Health.csv',
        ['SkuCode','SkuName','Category','PackSize','Jun30TotalQty','Jun30SellableGoodQty','Jun30BadQty','Jun30DeepQty',
         'SalesUnits_18d','AvgDailySales','TxnEvents_18d','LastTxnDate','DaysOfStock','VelocityClass',
         'ABC_Class','XYZ_Class','ABC_XYZ','IsDeadStock','EarliestLotExpiry','DaysToExpiry','FEFO_Status'],
        sku_health_rows
    )
    print(f"    (SKU Health: vel={dict(vel_counts)}, abc={dict(abc_counts)}, fefo={dict(fefo_counts)})")

    # ── 9. DIM_SKU & DIM_BIN ──
    write_csv('Dim_SKU.csv',
        ['SkuCode','SkuName','Category','PackSize','PrimaryZone','IsFreshProduce'],
        [[k, v['name'][:70], v['cat'], v['pack'], v['zone'], 1 if v['cat'] in ('Fruits & Vegetables','Dairy, Bread & Eggs') else 0]
         for k, v in sorted(sku_meta.items())]
    )
    write_csv('Dim_Bin.csv',
        ['Bin','Zone','FloorCode','BinType','Section','IsSellableZone'],
        [[k, v['zone'], v['floor'], v['binType'], v['section'], v['sell']] for k, v in sorted(bin_meta.items())]
    )

    # ── 10. UNPIVOTED KPI SUMMARY TABLES (13-day & 8-week) ──
    for sn, outn in [('Last 13 Days Matrics','Fact_KPI_Daily_13d.csv'), ('Last 8 Weeks Matrics','Fact_KPI_Weekly_8w.csv')]:
        raw_rows = list(iter_sheet(sn))
        cols = list(raw_rows[0].keys())
        period_cols = cols[2:]
        unpiv = []
        for r in raw_rows:
            m = r.get('Metric','').strip()
            b = r.get('Bucket','').strip()
            for pc in period_cols:
                val = r.get(pc,'').strip()
                if val in ('','-'): val = ''
                unpiv.append([pc.strip(), b, m, val])
        write_csv(outn, ['PeriodLabel','Bucket','Metric','Value'], unpiv)

    # ── 11. BUILD PRE-AGGREGATED JSON FOR 6-PAGE CONTROL TOWER DASHBOARD ──
    # Putaway daily unified (May 31 - Jun 30!)
    put_daily = defaultdict(lambda: {'rows':0,'rec':0,'put':0,'rem':0,'disc':0,'exc':0,'ongoing':0})
    put_vendor = defaultdict(lambda: {'rows':0,'rec':0,'put':0,'disc':0,'rem':0})
    put_sku_disc = defaultdict(lambda: {'name':'','rec':0,'put':0,'disc':0,'rows':0})
    put_shift = defaultdict(lambda: {'rows':0,'rec':0,'put':0,'disc':0})
    for v in put_map.values():
        dt = v['grnDate']
        if dt.startswith('202'):
            p = put_daily[dt]
            p['rows']+=1; p['rec']+=v['rec']; p['put']+=v['put']; p['rem']+=v['rem']; p['disc']+=v['disc']; p['exc']+=v['exc']
            if v['status'] != 'Done': p['ongoing']+=1
        pv = put_vendor[v['vendor'] or 'Unknown']
        pv['rows']+=1; pv['rec']+=v['rec']; pv['put']+=v['put']; pv['disc']+=v['disc']; pv['rem']+=v['rem']
        ps = put_sku_disc[v['skuCode']]
        ps['name'] = v['skuName'][:46]; ps['rec']+=v['rec']; ps['put']+=v['put']; ps['disc']+=v['disc']; ps['rows']+=1
        psh = put_shift[v['shift']]
        psh['rows']+=1; psh['rec']+=v['rec']; psh['put']+=v['put']; psh['disc']+=v['disc']

    # Orders shift & daily stats
    ord_shift = defaultdict(lambda: {'orders':0,'del':0,'can':0,'rto':0,'at':[],'apat':[],'apt':[],'aht':[],'adt':[],'sla10':0})
    ord_daily = defaultdict(lambda: {'orders':0,'del':0,'can':0,'rto':0,'at':[],'apat':[],'apt':[],'aht':[],'adt':[],'sla10':0})
    ord_hr = defaultdict(lambda: {'orders':0,'del':0,'at':[],'apt':[],'aht':[]})
    for r in ord_rows:
        dt, hr, sh, st = r[1], r[3], r[4], r[5]
        for grp in (ord_shift[sh], ord_daily[dt]):
            grp['orders']+=1
            if st=='DELIVERED': grp['del']+=1
            elif st=='CANCELLED': grp['can']+=1
            elif st=='RETURN_TO_ORIGIN': grp['rto']+=1
            if st=='DELIVERED':
                if r[9]!='': grp['at'].append(to_float(r[9]))
                if r[10]!='': grp['apat'].append(to_float(r[10]))
                if r[11]!='': grp['apt'].append(to_float(r[11]))
                if r[12]!='': grp['aht'].append(to_float(r[12]))
                if r[13]!='': grp['adt'].append(to_float(r[13]))
                if r[14]==1: grp['sla10']+=1
        if hr!='':
            ord_hr[int(hr)]['orders']+=1
            if st=='DELIVERED':
                ord_hr[int(hr)]['del']+=1
                if r[9]!='': ord_hr[int(hr)]['at'].append(to_float(r[9]))
                if r[11]!='': ord_hr[int(hr)]['apt'].append(to_float(r[11]))
                if r[12]!='': ord_hr[int(hr)]['aht'].append(to_float(r[12]))

    avg = lambda a: round(sum(a)/len(a),1) if a else 0.0

    # Inventory snapshots (6 unique dates)
    inv_snaps = defaultdict(lambda: {'total':0,'good':0,'bad':0,'deep':0,'inprog':0,'sell_total':0,'sell_good':0,'skus':set(),'bins':set()})
    z30 = defaultdict(lambda: {'qty':0,'sell':1,'skus':set()})
    for r in inv_rows:
        dt, bn, zn, sell, sku, bkt, tq = r[0], r[1], r[2], r[3], r[5], r[7], r[8]
        s = inv_snaps[dt]
        s['total']+=tq; s['skus'].add(sku); s['bins'].add(bn)
        if bkt=='Good': s['good']+=tq
        elif bkt=='Bad': s['bad']+=tq
        elif bkt=='Deep': s['deep']+=tq
        elif bkt=='InProgress': s['inprog']+=tq
        if sell==1:
            s['sell_total']+=tq
            if bkt=='Good': s['sell_good']+=tq
        if dt=='2026-06-30':
            z30[zn]['qty']+=tq; z30[zn]['sell']=sell; z30[zn]['skus'].add(sku)

    # CC daily, bins, skus, heatmap (Date x BinPrefix)
    cc_daily = defaultdict(lambda: {'rows':0,'match':0,'bk':0,'sc':0,'abs_v':0,'net_v':0,'mrp_v':0})
    cc_bins = defaultdict(lambda: {'rows':0,'abs_v':0,'net_v':0,'bk':0,'sc':0})
    cc_skus = defaultdict(lambda: {'name':'','rows':0,'abs_v':0,'net_v':0,'bk':0,'sc':0,'mrp_v':0,'zero_mrp':0})
    cc_heat = defaultdict(lambda: defaultdict(int)) # aisle -> date -> abs_var
    for r in cc_rows:
        if r[21]==1: continue # skip 47 incomplete rows for stats
        dt, sku, sname, bn, bk, sc, abs_v, mrp_v, is_m, zm = r[0], r[4], r[5], r[6], r[12], r[13], r[16], r[18], r[19], r[20]
        d = cc_daily[dt]; d['rows']+=1; d['match']+=is_m; d['bk']+=bk; d['sc']+=sc; d['abs_v']+=abs_v; d['net_v']+=(sc-bk); d['mrp_v']+=mrp_v
        b = cc_bins[bn]; b['rows']+=1; b['abs_v']+=abs_v; b['net_v']+=(sc-bk); b['bk']+=bk; b['sc']+=sc
        s = cc_skus[sku]; s['name']=sname[:42]; s['rows']+=1; s['abs_v']+=abs_v; s['net_v']+=(sc-bk); s['bk']+=bk; s['sc']+=sc; s['mrp_v']+=mrp_v; s['zero_mrp']+=zm
        parts = bn.split('-')
        aisle = f'{parts[0]}-{parts[1]}' if len(parts)>=2 and parts[0]=='NBP' else bn[:11]
        cc_heat[aisle][dt] += abs_v

    # Exceptions / Action Centre table
    exceptions = []
    # Top CC SKU exceptions
    for sku, s in sorted(cc_skus.items(), key=lambda x: -x[1]['abs_v'])[:10]:
        sev = 'CRITICAL' if s['abs_v'] >= 50 else 'HIGH'
        action = 'Daily blind count + produce shrink audit; fix MRP=0 master' if s['zero_mrp']>0 else 'Verify lot/bin mapping & GRN receiving count'
        exceptions.append(['Cycle Count Variance', f"{s['name']} ({s['rows']} audits)", '2026-06-17..30', s['abs_v'], sev, 'IRA % / Shrinkage', action])
    # Top CC Bin exceptions
    for bn, b in sorted(cc_bins.items(), key=lambda x: -x[1]['abs_v'])[:8]:
        sev = 'CRITICAL' if b['abs_v'] >= 60 else 'HIGH'
        exceptions.append(['Repeat Bin Mismatch', f"{bn} ({b['rows']} counts)", '2026-06-17..30', b['abs_v'], sev, 'Bin Accuracy %', 'Bin freeze, physical recount & slotting review'])
    # Top Putaway SKU exceptions
    for sku, ps in sorted(put_sku_disc.items(), key=lambda x: -x[1]['disc'])[:6]:
        exceptions.append(['Putaway Discrepancy', ps['name'] or sku[:12], '2026-05-31..06-30', int(ps['disc']), 'HIGH' if ps['disc']>=80 else 'MEDIUM', 'Putaway Accuracy %', 'Dock GRN 2-step scan + vendor debit note review'])
    # Operational SLA / Bottleneck exceptions
    exceptions.append(['Evening Handshake Bottleneck','Hours 20:00–21:59 (AHT 204s vs 106s AM)','2026-06-20..30',98,'CRITICAL','AHT (+93%) / SLA 10m','Reallocate 2 packers/runners to dispatch staging 7–10 PM'])
    exceptions.append(['Inbound Vendor Discrepancy','GZB-FRESH-MH-Afjalpur (3.41% vs 0.85% Dry)','2026-05-31..06-30',1771,'CRITICAL','Vendor Disc %','Mandatory dock crate-weight verification on fresh arrivals'])
    exceptions.append(['Data Quality / Master Gap','142 Fresh Cycle-Count Rows Have MRP = ₹0','2026-06-17..30',142,'MEDIUM','MRP Exposure ₹','Populate daily Fresh MRP feed from ERP to track true loss'])
    exceptions.append(['Dead Stock / Zero Movement',f"{sum(1 for r in sku_health_rows if r[17]==1)} Sellable SKUs with 0 Sales (18d)",'2026-06-13..30',sum(r[5] for r in sku_health_rows if r[17]==1),'MEDIUM','Dead Stock Units','Markdown/liquidation review & reorder block'])
    write_csv('Fact_Exceptions.csv',
        ['IssueCategory','Entity','DateRange','ImpactQty','Severity','RelevantKPI','RecommendedAction'],
        exceptions
    )

    # Top packers anonymized
    pk_agg = defaultdict(lambda: {'orders':0,'apt':[],'aht':[]})
    for r in ord_rows:
        if r[5]=='DELIVERED' and r[6].startswith('Packer_'):
            pk_agg[r[6]]['orders']+=1
            if r[11]!='': pk_agg[r[6]]['apt'].append(to_float(r[11]))
            if r[12]!='': pk_agg[r[6]]['aht'].append(to_float(r[12]))

    # ABC-XYZ Matrix
    abcxyz = Counter(r[16] for r in sku_health_rows)
    dead_skus = sum(1 for r in sku_health_rows if r[17]==1)
    dead_units = sum(r[5] for r in sku_health_rows if r[17]==1)

    ct = {
        'meta': {
            'store': 'NOD064S - NOD-Bajidpur (Noida)',
            'putaway_total_unified': len(put_rows),
            'putaway_master_raw': 42236,
            'cc_total': len(cc_rows),
            'cc_valid': sum(1 for r in cc_rows if r[21]==0),
            'cc_incomplete': sum(1 for r in cc_rows if r[21]==1),
            'orders_total': len(ord_rows),
            'orders_dup_removed': ord_dup,
            'txn_unified_events': txn_dedup_n,
            'dead_skus': dead_skus,
            'dead_units': int(dead_units),
        },
        'putaway_daily': [{'d':k,'rows':v['rows'],'rec':int(v['rec']),'put':int(v['put']),'rem':int(v['rem']),'disc':int(v['disc']),'exc':int(v['exc']),'pct':round(v['disc']/max(v['rec'],1)*100,2)} for k,v in sorted(put_daily.items())],
        'putaway_vendor': sorted([{'vendor':k,'rec':int(v['rec']),'put':int(v['put']),'disc':int(v['disc']),'pct':round(v['disc']/max(v['rec'],1)*100,2)} for k,v in put_vendor.items()], key=lambda x:-x['disc']),
        'putaway_top_skus': sorted([{'name':v['name'] or k[:12],'rec':int(v['rec']),'disc':int(v['disc']),'pct':round(v['disc']/max(v['rec'],1)*100,2)} for k,v in put_sku_disc.items()], key=lambda x:-x['disc'])[:12],
        'putaway_shift': [{'shift':k,'rows':v['rows'],'rec':int(v['rec']),'put':int(v['put']),'disc':int(v['disc']),'pct':round(v['disc']/max(v['rec'],1)*100,2)} for k,v in put_shift.items()],
        'orders_daily': [{'d':k,'orders':v['orders'],'del':v['del'],'can':v['can'],'rto':v['rto'],'at':avg(v['at']),'apat':avg(v['apat']),'apt':avg(v['apt']),'aht':avg(v['aht']),'adt':avg(v['adt']),'sla10':round(v['sla10']/max(v['del'],1)*100,1)} for k,v in sorted(ord_daily.items())],
        'orders_shift': [{'shift':k,'orders':v['orders'],'del':v['del'],'can':v['can'],'at':avg(v['at']),'apt':avg(v['apt']),'aht':avg(v['aht']),'adt':avg(v['adt']),'sla10':round(v['sla10']/max(v['del'],1)*100,1)} for k,v in ord_shift.items()],
        'orders_hourly': [{'h':h,'orders':v['orders'],'at':avg(v['at']),'apt':avg(v['apt']),'aht':avg(v['aht'])} for h,v in sorted(ord_hr.items()) if v['orders']>=5],
        'packers_top12': sorted([{'id':k,'orders':v['orders'],'apt':avg(v['apt']),'aht':avg(v['aht'])} for k,v in pk_agg.items()], key=lambda x:-x['orders'])[:12],
        'inv_snaps': [{'d':k,'total':int(v['total']),'good':int(v['good']),'bad':int(v['bad']),'deep':int(v['deep']),'inprog':int(v['inprog']),'sell_total':int(v['sell_total']),'sell_good':int(v['sell_good']),'skus':len(v['skus']),'bins':len(v['bins'])} for k,v in sorted(inv_snaps.items())],
        'zones_jun30': sorted([{'zone':k,'qty':int(v['qty']),'sell':v['sell'],'skus':len(v['skus'])} for k,v in z30.items()], key=lambda x:-x['qty']),
        'cc_daily': [{'d':k,'rows':v['rows'],'match':v['match'],'bk':int(v['bk']),'sc':int(v['sc']),'abs_v':int(v['abs_v']),'net_v':int(v['net_v']),'mrp_v':round(v['mrp_v'],0)} for k,v in sorted(cc_daily.items())],
        'cc_top_skus': sorted([{'name':v['name'],'rows':v['rows'],'bk':int(v['bk']),'sc':int(v['sc']),'abs_v':int(v['abs_v']),'net_v':int(v['net_v']),'mrp_v':round(v['mrp_v'],0),'zero_mrp':v['zero_mrp']} for v in cc_skus.values()], key=lambda x:-x['abs_v'])[:10],
        'cc_top_bins': sorted([{'bin':k,'rows':v['rows'],'abs_v':int(v['abs_v']),'net_v':int(v['net_v'])} for k,v in cc_bins.items()], key=lambda x:-x['abs_v'])[:10],
        'cc_heatmap': {
            'aisles': [k for k,_ in sorted(cc_heat.items(), key=lambda x:-sum(x[1].values()))[:8]],
            'dates': sorted(cc_daily.keys()),
            'values': {k: dict(v) for k,v in cc_heat.items()}
        },
        'sku_health': {
            'velocity': dict(vel_counts),
            'abc': dict(abc_counts),
            'fefo': dict(fefo_counts),
            'abcxyz': dict(abcxyz),
            'total_skus': len(sku_health_rows),
            'dead_skus': dead_skus,
            'dead_units': int(dead_units),
            'top_fast_skus': sorted([{'name':r[1],'cat':r[2],'sales':r[8],'stock':r[5],'dos':r[12],'cls':r[16]} for r in sku_health_rows if r[8]>0], key=lambda x:-x['sales'])[:10],
            'top_dead_skus': sorted([{'name':r[1],'cat':r[2],'stock':r[5],'last':r[11],'fefo':r[20]} for r in sku_health_rows if r[17]==1], key=lambda x:-x['stock'])[:10],
        },
        'txn_daily': [],
        'exceptions': exceptions,
        'kpi_13d': {},
        'kpi_8w': {},
    }
    # Add daily txn totals
    td = defaultdict(lambda: {'in':0,'out':0,'pick':0,'mov':0,'adj':0})
    for dt,sh,fl,tp in txn_agg:
        cnt = txn_agg[(dt,sh,fl,tp)]['events']
        if fl=='IN': td[dt]['in']+=cnt
        elif fl=='OUT': td[dt]['out']+=cnt
        elif fl=='PICKED': td[dt]['pick']+=cnt
        elif fl=='MOVEMENT': td[dt]['mov']+=cnt
        elif fl=='ADJUSTMENT': td[dt]['adj']+=cnt
    ct['txn_daily'] = [{'d':k,**v} for k,v in sorted(td.items())]

    # Add key 8-week and 13-day KPIs
    for r in iter_sheet('Last 8 Weeks Matrics'):
        m = r.get('Metric','').strip()
        if m in ['# Orders (Daily Average)','U2O','Outbound IPP','Total Defects (%)','DH Defects (%)','CAT Defects (%)','Stale Rotten (%)','# Return Orders','# RTO','Complete Manual FCC (%)','Auto FCC (%)','RB Bag Suggested (%)']:
            ct['kpi_8w'][m] = {k:v for k,v in list(r.items())[2:]}
    for r in iter_sheet('Last 13 Days Matrics'):
        m = r.get('Metric','').strip()
        if m in ['# Orders (Daily Average)','U2O','Outbound IPP','Total Defects (%)','DH Defects (%)','Stale Rotten (%)','# Return Orders','# RTO','Complete Manual FCC (%)']:
            ct['kpi_13d'][m] = {k:v for k,v in list(r.items())[2:]}

    with open(JSON_OUT, 'w') as f:
        json.dump(ct, f)
    print(f"Wrote {JSON_OUT} ({os.path.getsize(JSON_OUT)/1024:.1f} KB)")
print("ETL COMPLETE!")
