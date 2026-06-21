"""
OCR tekrar çalıştırmadan, DB'deki ingredients_json üzerinden
puanları yeni algoritmayla günceller.
"""
import sqlite3, json, math, sys
sys.path.insert(0, __import__('os').path.dirname(__file__))
from analyzer import _calculate_score, _build_summary

conn = sqlite3.connect('kozmetik_analiz.db')
conn.row_factory = sqlite3.Row
rows = conn.execute('SELECT id, ingredients_json, product_type FROM analyses').fetchall()

guncellenen = 0
for row in rows:
    ingr = json.loads(row['ingredients_json'] or '[]')
    score = _calculate_score(ingr, row['product_type'] or 'Kozmetik Ürün')
    summary, recommendation = _build_summary(ingr, score)
    conn.execute(
        'UPDATE analyses SET safety_score=?, summary=?, recommendation=? WHERE id=?',
        (score, summary, recommendation, row['id'])
    )
    guncellenen += 1

conn.commit()

# İstatistik
puanlar = [r['safety_score'] for r in conn.execute('SELECT safety_score FROM analyses').fetchall()]
conn.close()

n   = len(puanlar)
ort = sum(puanlar) / n
std = math.sqrt(sum((p - ort)**2 for p in puanlar) / n)
mn, mx = min(puanlar), max(puanlar)
med = sorted(puanlar)[n // 2]

print(f"\n{guncellenen} kayit guncellendi.\n")
print(f"  Ortalama  : {ort:.1f}")
print(f"  Std sapma : {std:.1f}")
print(f"  Min / Max : {mn} / {mx}")
print(f"  Medyan    : {med}")
print()
for etiket, lo, hi in [
    ("Guvenli  (>=80)", 80, 96),
    ("Iyi      (60-79)", 60, 80),
    ("Dikkatli (35-59)", 35, 60),
    ("Riskli   (<35) ", 0,  35),
]:
    sayi = sum(1 for p in puanlar if lo <= p < hi)
    bar  = "#" * sayi
    print(f"  {etiket}: {sayi:>4} urun  {bar}")
print()
