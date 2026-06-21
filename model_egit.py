"""
Kozmetik içerik maddelerini risk seviyesine göre sınıflandıran ML modeli.

Eğitim verisi : analyzer.py içindeki _DB veritabanı (387 INCI maddesi)
Özellik       : TF-IDF karakter n-gramları (ingredient INCI adı)
Etiket        : risk_level → "güvenli" / "dikkatli kullan" / "riskli"
Algoritma     : Random Forest Classifier
Çıktı         : model.pkl  (Pipeline: TfidfVectorizer + RandomForestClassifier)
"""

import pickle
import sys
import os

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline

# analyzer.py'yi aynı klasörden içe aktar
sys.path.insert(0, os.path.dirname(__file__))
from analyzer import _DB

# ─────────────────────────────────────────────────────────────────────────────
# 1. Eğitim verisini hazırla
# ─────────────────────────────────────────────────────────────────────────────

X = list(_DB.keys())               # INCI adları (küçük harf)
y = [v[1] for v in _DB.values()]   # risk seviyeleri

label_counts = {}
for label in y:
    label_counts[label] = label_counts.get(label, 0) + 1

print("=" * 55)
print("  KOZMETİK GÜVENLİK ML MODELİ — EĞİTİM")
print("=" * 55)
print(f"\nToplam örnek sayısı : {len(X)}")
for lbl, cnt in sorted(label_counts.items()):
    print(f"  {lbl:20s}: {cnt}")

# ─────────────────────────────────────────────────────────────────────────────
# 2. Pipeline tanımla
#    TF-IDF karakter n-gramları (2-4): "glycol", "paraben", "siloxane" gibi
#    alt dizileri otomatik olarak yakalar.
# ─────────────────────────────────────────────────────────────────────────────

pipeline = Pipeline([
    ("tfidf", TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(2, 4),
        min_df=1,
        max_features=8000,
        sublinear_tf=True,
    )),
    ("clf", RandomForestClassifier(
        n_estimators=300,
        max_depth=None,
        min_samples_leaf=1,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )),
])

# ─────────────────────────────────────────────────────────────────────────────
# 3. Çapraz doğrulama (Stratified 5-Fold)
# ─────────────────────────────────────────────────────────────────────────────

print("\n[1/3] 5-Fold çapraz doğrulama yapılıyor...")
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
cv_scores = cross_val_score(pipeline, X, y, cv=cv, scoring="accuracy", n_jobs=-1)

print(f"  CV doğruluk (her fold) : {' / '.join(f'{s:.1%}' for s in cv_scores)}")
print(f"  CV ortalama doğruluk   : {cv_scores.mean():.1%}  (±{cv_scores.std():.1%})")

# ─────────────────────────────────────────────────────────────────────────────
# 4. Train / Test split değerlendirmesi
# ─────────────────────────────────────────────────────────────────────────────

print("\n[2/3] Train/Test (%80/%20) değerlendirmesi...")
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)

pipeline.fit(X_train, y_train)
y_pred = pipeline.predict(X_test)

test_acc = accuracy_score(y_test, y_pred)
train_acc = accuracy_score(y_train, pipeline.predict(X_train))

print(f"  Eğitim seti doğruluk   : {train_acc:.1%}")
print(f"  Test seti doğruluk     : {test_acc:.1%}")
print()
print(classification_report(y_test, y_pred, zero_division=0))

# ─────────────────────────────────────────────────────────────────────────────
# 5. Tüm veri ile son modeli eğit ve kaydet
# ─────────────────────────────────────────────────────────────────────────────

print("[3/3] Tüm veriyle final model eğitiliyor...")
pipeline.fit(X, y)
final_acc = accuracy_score(y, pipeline.predict(X))
print(f"  Final eğitim doğruluğu : {final_acc:.1%}")

model_path = os.path.join(os.path.dirname(__file__), "model.pkl")
with open(model_path, "wb") as f:
    pickle.dump(pipeline, f, protocol=pickle.HIGHEST_PROTOCOL)

print(f"\n  Model kaydedildi: {model_path}")

# ─────────────────────────────────────────────────────────────────────────────
# 6. Örnek tahminler (demo)
# ─────────────────────────────────────────────────────────────────────────────

demo_ingredients = [
    "polyethylene glycol",
    "sodium lauryl glucoside",
    "isopropylparaben",
    "chamomile flower extract",
    "amodimethicone copolyol",
    "bis-aminopropyl dimethicone",
    "hexylene glycol",
    "potassium cocoyl hydrolyzed collagen",
    "triethanolamine lauryl sulfate",
    "rosa canina leaf extract",
]

print("\n── Örnek Tahminler ──────────────────────────────────")
print(f"{'Madde':<42} {'Tahmin':<20} {'Güven'}")
print("-" * 72)
for ing in demo_ingredients:
    proba = pipeline.predict_proba([ing])[0]
    idx   = int(np.argmax(proba))
    label = pipeline.classes_[idx]
    conf  = proba[idx]
    flag  = "" if conf >= 0.70 else "  ⚠ belirsiz"
    print(f"{ing:<42} {label:<20} {conf:.0%}{flag}")

print("\nTamamlandı.")
