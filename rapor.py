import sqlite3, json, math

conn = sqlite3.connect('kozmetik_analiz.db')
conn.row_factory = sqlite3.Row
rows = conn.execute('SELECT safety_score, ingredients_json, product_type FROM analyses').fetchall()
conn.close()

def eski_puan(ingr):
    r = sum(1 for i in ingr if i.get('risk_level') == 'riskli')
    d = sum(1 for i in ingr if i.get('risk_level') == 'dikkatli kullan')
    b = sum(1 for i in ingr if i.get('risk_level') == 'bilinmiyor')
    return max(0, 100 - min(60, r * 15) - min(25, d * 4) - min(10, b * 1))

yeni_puanlar = []
eski_puanlar = []

for row in rows:
    ingr = json.loads(row['ingredients_json'] or '[]')
    yeni_puanlar.append(row['safety_score'])
    eski_puanlar.append(eski_puan(ingr))

SEP  = "=" * 56
LINE = "-" * 40

def istatistik(puanlar, baslik):
    n   = len(puanlar)
    ort = sum(puanlar) / n
    var = sum((p - ort) ** 2 for p in puanlar) / n
    std = math.sqrt(var)
    mn  = min(puanlar)
    mx  = max(puanlar)
    med = sorted(puanlar)[n // 2]
    araliklar = [
        ("Guvenli   (>=80)", [p for p in puanlar if p >= 80]),
        ("Iyi       (60-79)", [p for p in puanlar if 60 <= p < 80]),
        ("Dikkatli  (40-59)", [p for p in puanlar if 40 <= p < 60]),
        ("Riskli    ( <40) ", [p for p in puanlar if p < 40]),
    ]
    print(f"  {baslik}")
    print(f"  {LINE}")
    print(f"  Ortalama   : {ort:.1f}")
    print(f"  Std sapma  : {std:.1f}")
    print(f"  Min / Max  : {mn} / {mx}")
    print(f"  Medyan     : {med}")
    print()
    for etiket, grup in araliklar:
        bar = "#" * min(len(grup), 50)
        print(f"  {etiket}: {len(grup):>4} urun  {bar}")
    print()

def bant(p):
    if p >= 80: return "guvenli"
    if p >= 60: return "iyi"
    if p >= 40: return "dikkatli"
    return "riskli"

print()
print(SEP)
print("  PUANLAMA ALGORITMASI KARSILASTIRMA RAPORU")
print(f"  Toplam analiz: {len(yeni_puanlar)}")
print(SEP)
print()
istatistik(eski_puanlar, "ESKI ALGORITMA  (sabit ceza, pozisyon yok)")
istatistik(yeni_puanlar, "YENI ALGORITMA  (pozisyon agirlikli, urun tipi bazli)")

farklar  = [y - e for y, e in zip(yeni_puanlar, eski_puanlar)]
artan    = sum(1 for f in farklar if f > 0)
dusen    = sum(1 for f in farklar if f < 0)
ayni     = sum(1 for f in farklar if f == 0)
ort_fark = sum(farklar) / len(farklar)

print("  PUAN DEGISIMI  (yeni - eski)")
print(f"  {LINE}")
print(f"  Puan artan urun  : {artan}")
print(f"  Puan dusen urun  : {dusen}")
print(f"  Ayni kalan       : {ayni}")
print(f"  Ortalama fark    : {ort_fark:+.1f}")
print(f"  Max artis        : +{max(farklar)}")
print(f"  Max dusus        : {min(farklar)}")
print()

gecis = {"guvenli_->_alt": 0, "alt_->_guvenli": 0,
         "iyi_->_dikkatli": 0, "dikkatli_->_iyi": 0}

for e, y in zip(eski_puanlar, yeni_puanlar):
    be, by = bant(e), bant(y)
    if be == "guvenli" and by != "guvenli":
        gecis["guvenli_->_alt"] += 1
    elif be != "guvenli" and by == "guvenli":
        gecis["alt_->_guvenli"] += 1
    if be == "iyi" and by == "dikkatli":
        gecis["iyi_->_dikkatli"] += 1
    elif be == "dikkatli" and by == "iyi":
        gecis["dikkatli_->_iyi"] += 1

print("  KATEGORI GECISLERI")
print(f"  {LINE}")
print(f"  Guvenli  -> alt bant  : {gecis['guvenli_->_alt']}")
print(f"  Alt bant -> Guvenli   : {gecis['alt_->_guvenli']}")
print(f"  Iyi      -> Dikkatli  : {gecis['iyi_->_dikkatli']}")
print(f"  Dikkatli -> Iyi       : {gecis['dikkatli_->_iyi']}")
print()

# Urun tipi dagilimi (yeni algoritma)
tip_puanlar = {}
for row, yp in zip(rows, yeni_puanlar):
    tip = row['product_type'] or 'Bilinmiyor'
    tip_puanlar.setdefault(tip, []).append(yp)

print("  URUN TIPINE GORE ORTALAMA PUAN (yeni algoritma)")
print(f"  {LINE}")
for tip, puanlar in sorted(tip_puanlar.items(), key=lambda x: -sum(x[1])/len(x[1])):
    ort = sum(puanlar) / len(puanlar)
    print(f"  {tip:<28}: ort {ort:>5.1f}  (n={len(puanlar)})")
print()
print(SEP)
