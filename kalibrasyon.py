import sqlite3, json, math

conn = sqlite3.connect('kozmetik_analiz.db')
conn.row_factory = sqlite3.Row
rows = conn.execute('SELECT ingredients_json, product_type FROM analyses').fetchall()
conn.close()

_BASE = {
    "Serum": 90, "Nemlendirici Krem": 90, "Maske": 89,
    "Tonik / Toner": 89, "Vücut Losyonu": 89, "Losyon": 89,
    "Jel": 88, "Göz Makyajı": 88, "Maskara": 87,
    "Güneş Kremi": 87, "Temizleyici": 87,
    "Şampuan": 86, "Saç Kremi / Krem Balsam": 86,
    "Fondöten": 85, "Deodorant": 85,
    "Tırnak Ürünü": 83, "Dudak Ürünü": 83,
    "Parfüm / Kolonya": 80, "Kozmetik Ürün": 88,
}

def _w(pos):
    if pos <= 2:  return 2.0
    if pos <= 5:  return 1.5
    if pos <= 9:  return 1.2
    if pos <= 14: return 1.0
    return 0.7

def hesapla(ingr, pt, r_m, d_m, r_cap, d_cap, clamp_min=35):
    base  = _BASE.get(pt, 88)
    total = len(ingr)
    if total == 0:
        return base
    rp = dp = rc = dc = 0
    for pos, i in enumerate(ingr):
        w = _w(pos)
        lvl = i.get('risk_level', '')
        if lvl == 'riskli':
            rp += r_m * w; rc += 1
        elif lvl == 'dikkatli kullan':
            dp += d_m * w; dc += 1
    rp = min(rp, r_cap)
    dp = min(dp, d_cap)
    ratio_p = 0
    if rc / total > 0.25:   ratio_p += 8
    elif rc / total > 0.15: ratio_p += 5
    if dc / total > 0.50:   ratio_p += 5
    elif dc / total > 0.35: ratio_p += 3
    adj = -2 if total < 5 else (2 if total >= 25 else (1 if total >= 15 else 0))
    return int(max(clamp_min, min(95, round(base - rp - dp - ratio_p + adj))))

all_ingr = [(json.loads(r['ingredients_json'] or '[]'), r['product_type']) for r in rows]

print(f"\n{'R_M':>4} {'D_M':>4} {'R_CAP':>5} {'D_CAP':>5}  "
      f"{'ORT':>5} {'STD':>5} {'MIN':>4} {'MAX':>4}  "
      f"{'G>=80':>6} {'I60+':>5} {'D35+':>5} {'R<35':>5}")
print("-" * 80)

combos = [
    (25, 2.0, 58, 55),
    (25, 2.0, 58, 58),
    (25, 2.0, 58, 60),
    (25, 1.8, 58, 58),
    (25, 1.8, 58, 55),
    (25, 2.2, 58, 58),
    (25, 2.5, 58, 58),
    (25, 2.0, 56, 56),
    (25, 1.5, 58, 58),
    (25, 1.7, 58, 58),
]

best = None
for r_m, d_m, r_cap, d_cap in combos:
    puanlar = [hesapla(ingr, pt, r_m, d_m, r_cap, d_cap) for ingr, pt in all_ingr]
    n   = len(puanlar)
    ort = sum(puanlar) / n
    std = math.sqrt(sum((p - ort)**2 for p in puanlar) / n)
    mn, mx = min(puanlar), max(puanlar)
    g   = sum(1 for p in puanlar if p >= 80)
    iyi = sum(1 for p in puanlar if 60 <= p < 80)
    dkt = sum(1 for p in puanlar if 40 <= p < 60)
    rsk = sum(1 for p in puanlar if p < 40)
    hedef = 60 <= ort <= 65 and 5 <= rsk <= 10
    flag = " <-- HEDEF" if hedef else ""
    if hedef and best is None:
        best = (r_m, d_m, r_cap, d_cap)
    print(f"{r_m:>4} {d_m:>4} {r_cap:>5} {d_cap:>5}  "
          f"{ort:>5.1f} {std:>5.1f} {mn:>4} {mx:>4}  "
          f"{g:>6} {iyi:>5} {dkt:>5} {rsk:>5}{flag}")

print()
if best:
    print(f"En iyi kombinasyon: r_mult={best[0]}, d_mult={best[1]}, r_cap={best[2]}, d_cap={best[3]}")
