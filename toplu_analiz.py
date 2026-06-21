"""
Toplu kozmetik etiket analizi.
uploads/ klasöründeki tüm fotoğrafları OCR + ML ile analiz eder,
sonuçları veritabanına kaydeder ve ilerlemeyi ekrana yazdırır.

Kullanım:
    python toplu_analiz.py               # yalnızca yeni fotoğrafları analiz et
    python toplu_analiz.py --yeniden     # tümünü yeniden analiz et (OCR + AI)
    python toplu_analiz.py --yeniden-ocr # tümünü yeni preprocessing pipeline ile yeniden OCR yap
"""

import io
import os
import re
import sys
import time

# Windows konsolunda UTF-8 desteği
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
else:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# Proje kökünü path'e ekle
sys.path.insert(0, os.path.dirname(__file__))

from analyzer import analyze_ingredients
from database import get_all_analyses, get_ocr_text_by_filename, init_db, save_analysis
from ocr import extract_text_from_image

# ─────────────────────────────────────────────────────────────────────────────
# Yapılandırma
# ─────────────────────────────────────────────────────────────────────────────

UPLOADS_DIR    = os.path.join(os.path.dirname(__file__), "uploads")
DESTEKLENEN    = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp"}
YENIDEN_FLAG   = "--yeniden" in sys.argv
YENIDEN_OCR    = "--yeniden-ocr" in sys.argv or "--yeniden-hesapla" in sys.argv

# ─────────────────────────────────────────────────────────────────────────────
# Yardımcı: doğal sıralama  →  urun (2) < urun (10)
# ─────────────────────────────────────────────────────────────────────────────

def _dogal_siralama(dosya_adi):
    parcalar = re.split(r'(\d+)', dosya_adi.lower())
    return [int(p) if p.isdigit() else p for p in parcalar]


# ─────────────────────────────────────────────────────────────────────────────
# ANSI renk sabitleri
# ─────────────────────────────────────────────────────────────────────────────

SIFIRLA  = "\033[0m"
YESIL    = "\033[92m"
SARI     = "\033[93m"
KIRMIZI  = "\033[91m"
MAVI     = "\033[94m"
KALIN    = "\033[1m"
GRI      = "\033[90m"
CYAN     = "\033[96m"

def _risk_rengi(risk_level):
    guvenli  = sum(1 for i in risk_level if i.get("risk_level") == "güvenli")
    dikkatli = sum(1 for i in risk_level if i.get("risk_level") == "dikkatli kullan")
    riskli   = sum(1 for i in risk_level if i.get("risk_level") == "riskli")
    return guvenli, dikkatli, riskli

def _puan_rengi(puan):
    if puan >= 80:  return YESIL
    if puan >= 60:  return MAVI
    if puan >= 40:  return SARI
    return KIRMIZI

def _kelime_fark(eski, yeni):
    """Eski ve yeni OCR metni arasındaki kelime farkını renkli döndürür."""
    if eski is None:
        return f"{GRI}yeni kayıt{SIFIRLA}"
    e, y = len((eski or "").split()), len((yeni or "").split())
    fark = y - e
    if fark > 0:
        return f"{YESIL}+{fark} kelime{SIFIRLA} ({e}→{y})"
    if fark < 0:
        return f"{SARI}{fark} kelime{SIFIRLA} ({e}→{y})"
    return f"{GRI}değişmedi ({y} kelime){SIFIRLA}"


# ─────────────────────────────────────────────────────────────────────────────
# Ana akış
# ─────────────────────────────────────────────────────────────────────────────

def main():
    os.system("")  # Windows ANSI etkinleştir

    init_db()

    # ── Fotoğraf listesi ──────────────────────────────────────────────────────
    if not os.path.isdir(UPLOADS_DIR):
        print(f"{KIRMIZI}HATA:{SIFIRLA} uploads/ klasörü bulunamadı: {UPLOADS_DIR}")
        sys.exit(1)

    tum_dosyalar = sorted(
        [f for f in os.listdir(UPLOADS_DIR)
         if os.path.splitext(f)[1].lower() in DESTEKLENEN],
        key=_dogal_siralama,
    )

    if not tum_dosyalar:
        print(f"{SARI}uploads/ klasöründe desteklenen fotoğraf bulunamadı.{SIFIRLA}")
        sys.exit(0)

    # ── Hangi dosyalar işlenecek? ─────────────────────────────────────────────
    if YENIDEN_FLAG or YENIDEN_OCR:
        analizlenecekler = tum_dosyalar
        atlananlar       = []
    else:
        mevcut_dosyalar  = {a["filename"] for a in get_all_analyses()}
        analizlenecekler = [f for f in tum_dosyalar if f not in mevcut_dosyalar]
        atlananlar       = [f for f in tum_dosyalar if f in mevcut_dosyalar]

    # ── Başlık ────────────────────────────────────────────────────────────────
    print()
    print(f"{KALIN}{'=' * 65}{SIFIRLA}")
    print(f"{KALIN}  TOPLU KOZMETİK ETİKET ANALİZİ{SIFIRLA}")
    print(f"{'=' * 65}")
    print(f"  Klasör          : {UPLOADS_DIR}")
    print(f"  Toplam fotoğraf : {len(tum_dosyalar)}")
    print(f"  Analizlenecek   : {KALIN}{len(analizlenecekler)}{SIFIRLA}")
    if atlananlar and not (YENIDEN_FLAG or YENIDEN_OCR):
        print(f"  Atlanacak       : {GRI}{len(atlananlar)} (zaten analiz edilmiş){SIFIRLA}")
    if YENIDEN_OCR:
        print(f"  Mod             : {CYAN}{KALIN}Yeniden OCR{SIFIRLA}"
              f"{GRI} — medyan filtre + kontrast + keskinleştirme{SIFIRLA}")
    elif YENIDEN_FLAG:
        print(f"  Mod             : {CYAN}{KALIN}Yeniden tam analiz{SIFIRLA}")
    print(f"{'=' * 65}")

    if not analizlenecekler:
        print(f"\n{YESIL}Tüm fotoğraflar zaten analiz edilmiş.{SIFIRLA}")
        print(f"{GRI}Yeniden OCR için: python toplu_analiz.py --yeniden-ocr{SIFIRLA}\n")
        _ozet_yazdir(tum_dosyalar)
        return

    print()

    # ── Analiz döngüsü ────────────────────────────────────────────────────────
    basari      = 0
    hata        = 0
    toplam_sure = 0.0
    toplam_kelime_artis = 0

    for idx, dosya_adi in enumerate(analizlenecekler, start=1):
        dosya_yolu = os.path.join(UPLOADS_DIR, dosya_adi)
        ilerleme   = f"[{idx:>3}/{len(analizlenecekler)}]"

        print(f"{GRI}{ilerleme}{SIFIRLA}  {KALIN}{dosya_adi}{SIFIRLA}")

        # Yeniden-OCR modunda eski metni sakla (karşılaştırma için)
        eski_metin = get_ocr_text_by_filename(dosya_adi) if YENIDEN_OCR else None

        t0 = time.time()
        try:
            # 1. OCR (yeni preprocessing: medyan filtre → kontrast → keskinleştirme)
            print(f"         {GRI}>> OCR (preprocessing pipeline)...{SIFIRLA}", end="", flush=True)
            ocr_metni  = extract_text_from_image(dosya_yolu)
            ocr_kelime = len(ocr_metni.split())

            if YENIDEN_OCR:
                fark_str = _kelime_fark(eski_metin, ocr_metni)
                eski_kelime = len((eski_metin or "").split())
                toplam_kelime_artis += ocr_kelime - eski_kelime
                print(f"\r         {GRI}>> OCR tamamlandı  {SIFIRLA}{fark_str}          ")
            else:
                print(f"\r         {GRI}>> OCR tamamlandı  ({ocr_kelime} kelime){SIFIRLA}    ")

            # 2. Analiz (AI)
            print(f"         {GRI}>> Analiz...{SIFIRLA}", end="", flush=True)
            sonuc = analyze_ingredients(ocr_metni)
            print(f"\r         {GRI}>> Analiz tamamlandı{SIFIRLA}          ")

            # 3. Veritabanını güncelle
            save_analysis(dosya_adi, ocr_metni, sonuc)

            # 4. Sonuç satırı
            sure      = time.time() - t0
            puan      = sonuc["safety_score"]
            guvenli, dikkatli, riskli = _risk_rengi(sonuc["ingredients"])
            renk      = _puan_rengi(puan)

            print(
                f"         Puan: {renk}{KALIN}{puan:>3}/100{SIFIRLA}  |  "
                f"{YESIL}G:{guvenli}{SIFIRLA}  "
                f"{SARI}D:{dikkatli}{SIFIRLA}  "
                f"{KIRMIZI}R:{riskli}{SIFIRLA}  |  "
                f"Ürün: {sonuc.get('product_type', '?')}  |  "
                f"{GRI}{sure:.1f}s{SIFIRLA}"
            )

            basari      += 1
            toplam_sure += sure

        except Exception as hata_mesaji:
            sure = time.time() - t0
            print(f"\r         {KIRMIZI}HATA: {hata_mesaji}{SIFIRLA}  ({sure:.1f}s)")
            hata += 1

        print()

    # ── Genel özet ────────────────────────────────────────────────────────────
    print(f"{'=' * 65}")
    print(f"{KALIN}  TAMAMLANDI{SIFIRLA}")
    print(f"{'=' * 65}")
    print(f"  Başarılı    : {YESIL}{basari}{SIFIRLA}")
    if hata:
        print(f"  Hatalı      : {KIRMIZI}{hata}{SIFIRLA}")
    ort_sure = toplam_sure / basari if basari else 0
    print(f"  Toplam süre : {toplam_sure:.1f}s  |  Ortalama: {ort_sure:.1f}s/fotoğraf")
    if YENIDEN_OCR and basari:
        isaretli = f"{YESIL}+{toplam_kelime_artis}{SIFIRLA}" if toplam_kelime_artis >= 0 else f"{SARI}{toplam_kelime_artis}{SIFIRLA}"
        print(f"  Toplam OCR  : {isaretli} kelime (preprocessing etkisi)")
    print()

    _ozet_yazdir(tum_dosyalar)


def _ozet_yazdir(tum_dosyalar):
    """Veritabanındaki tüm analizlerin istatistik özetini yazdırır."""
    analizler = get_all_analyses()
    if not analizler:
        return

    puanlar    = [a["safety_score"] for a in analizler]
    ort_puan   = sum(puanlar) / len(puanlar)
    guvenli_u  = sum(1 for p in puanlar if p >= 80)
    iyi_u      = sum(1 for p in puanlar if 60 <= p < 80)
    dikkatli_u = sum(1 for p in puanlar if 40 <= p < 60)
    riskli_u   = sum(1 for p in puanlar if p < 40)

    renk = _puan_rengi(ort_puan)

    print(f"{KALIN}  VERİTABANI ÖZETİ  ({len(analizler)} analiz){SIFIRLA}")
    print(f"  {'-' * 45}")
    print(f"  Ortalama güvenlik puanı : {renk}{KALIN}{ort_puan:.1f}/100{SIFIRLA}")
    print(f"  {YESIL}Güvenli  (≥80){SIFIRLA} : {guvenli_u} ürün")
    print(f"  {MAVI}İyi      (60-79){SIFIRLA}: {iyi_u} ürün")
    print(f"  {SARI}Dikkatli (40-59){SIFIRLA}: {dikkatli_u} ürün")
    print(f"  {KIRMIZI}Riskli   (<40) {SIFIRLA}: {riskli_u} ürün")
    print(f"{'=' * 65}\n")


if __name__ == "__main__":
    main()
