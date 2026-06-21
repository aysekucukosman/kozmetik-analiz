"""
Kozmetik güvenlik analizi — kural tabanlı veritabanı + ML yedek sınıflandırıcı.

Öncelik sırası:
  1. Tam eşleşme (_DB)
  2. Kısmi eşleşme + regex pattern kuralları
  3. ML modeli (model.pkl) — güven ≥ %70 ise tahmin, altında "belirsiz"
"""

import os
import pickle
import re

# ─────────────────────────────────────────────────────────────────────────────
# ML modeli yükle (model.pkl varsa; yoksa sadece kural tabanlı çalışır)
# ─────────────────────────────────────────────────────────────────────────────

_ML_MODEL = None
try:
    _model_path = os.path.join(os.path.dirname(__file__), "model.pkl")
    with open(_model_path, "rb") as _f:
        _ML_MODEL = pickle.load(_f)
except Exception:
    pass  # model.pkl bulunamadı veya okunamadı

# ─────────────────────────────────────────────────────────────────────────────
# Veritabani: key = kucuk harfli INCI adi
# value = (turkish_name, risk_level, reason, regulation)
# risk_level: "guvenli" | "dikkatli kullan" | "riskli"
# ─────────────────────────────────────────────────────────────────────────────

_DB = {
    # ══ GUVENLI ══
    "water":                          ("Su",                         "güvenli",       "Temel cozucu, tamamen guvenli.",                                "EWG: 1"),
    "aqua":                           ("Su",                         "güvenli",       "Temel cozucu, tamamen guvenli.",                                "EWG: 1"),
    "glycerin":                       ("Gliserin",                   "güvenli",       "Dogal nemlendirici, cilt icin guvenli.",                        "EWG: 1"),
    "glycerol":                       ("Gliserol",                   "güvenli",       "Gliserin ile ayni; nemlendirici.",                              "EWG: 1"),
    "sodium hyaluronate":             ("Sodyum Hiyaluronat",         "güvenli",       "Guclu nemlendirici; dusuk mol. agirlikli HA tuzu.",             "EWG: 1"),
    "hyaluronic acid":                ("Hiyaluronik Asit",           "güvenli",       "Guclu nemlendirici, cilt icin guvenli.",                        "EWG: 1"),
    "aloe barbadensis leaf juice":    ("Aloe Vera Ozsuyu",           "güvenli",       "Yatistirici ve nemlendirici.",                                  "EWG: 1"),
    "aloe barbadensis leaf extract":  ("Aloe Vera Ekstresi",         "güvenli",       "Yatistirici ve nemlendirici.",                                  "EWG: 1"),
    "aloe vera":                      ("Aloe Vera",                  "güvenli",       "Yatistirici ve nemlendirici.",                                  "EWG: 1"),
    "tocopherol":                     ("E Vitamini",                 "güvenli",       "Antioksidan, cilt bariyerini korur.",                           "EWG: 1"),
    "tocopheryl acetate":             ("E Vitamini Asetat",          "güvenli",       "Stabil E vitamini formu, antioksidan.",                         "EWG: 1-2"),
    "ascorbic acid":                  ("C Vitamini",                 "güvenli",       "Antioksidan, aydinlatici.",                                     "EWG: 1"),
    "ascorbyl glucoside":             ("C Vitamini Glikosit",        "güvenli",       "Stabil C vitamini turevidur.",                                  "EWG: 1"),
    "sodium ascorbyl phosphate":      ("Sodyum Askorbil Fosfat",     "güvenli",       "Stabil C vitamini turevidur.",                                  "EWG: 1"),
    "niacinamide":                    ("Niyasinamid (B3 Vitamini)",  "güvenli",       "Goz gozenek gorunumunu azaltir, aydinlatici.",                  "EWG: 1"),
    "panthenol":                      ("Panthenol (B5 Vitamini)",    "güvenli",       "Onarici ve nemlendirici.",                                      "EWG: 1"),
    "allantoin":                      ("Allantoin",                  "güvenli",       "Yatistirici, kikirdak otu bitkisinden elde edilir.",            "EWG: 1"),
    "squalane":                       ("Skualan",                    "güvenli",       "Hafif emollient, zeytin/seker kamisi kaynakli.",                "EWG: 1"),
    "caprylic/capric triglyceride":   ("Kaprilik/Kaprik Trigliserit","güvenli",       "Hindistancevizi kaynakli emollient.",                           "EWG: 1"),
    "jojoba seed oil":                ("Jojoba Tohum Yagi",          "güvenli",       "Sebum benzeri yapiyla cilt dostu.",                             "EWG: 1"),
    "simmondsia chinensis seed oil":  ("Jojoba Yagi",                "güvenli",       "Sebum benzeri yapiyla cilt dostu.",                             "EWG: 1"),
    "argania spinosa kernel oil":     ("Argan Yagi",                 "güvenli",       "E vitamini ve yag asidi zengini.",                              "EWG: 1"),
    "butyrospermum parkii butter":    ("Shea Yagi",                  "güvenli",       "Yogun nemlendirici, bariyer onarici.",                          "EWG: 1"),
    "butyrospermum parkii shea butter":("Shea Yagi",                 "güvenli",       "Yogun nemlendirici, bariyer onarici.",                          "EWG: 1"),
    "cocos nucifera oil":             ("Hindistancevizi Yagi",       "güvenli",       "Nemlendirici, antimikrobiyal ozellikli.",                       "EWG: 1"),
    "prunus amygdalus dulcis oil":    ("Tatli Badem Yagi",           "güvenli",       "Hafif emollient, A ve E vitamini icerir.",                      "EWG: 1"),
    "rosa canina fruit oil":          ("Kusburnu Yagi",              "güvenli",       "C vitamini zengini, rejeneratif yag.",                          "EWG: 1"),
    "helianthus annuus seed oil":     ("Aycicegi Tohum Yagi",        "güvenli",       "Linoleik asit zengini, hafif emollient.",                       "EWG: 1"),
    "titanium dioxide":               ("Titanyum Dioksit",           "güvenli",       "Fiziksel gunes filtresi, inert mineral.",                       "EC 1223/2009 Annex VI"),
    "zinc oxide":                     ("Cinko Oksit",                "güvenli",       "Fiziksel gunes filtresi, anti-enflamatuvar.",                   "EC 1223/2009 Annex VI"),
    "xanthan gum":                    ("Ksantan Gam",                "güvenli",       "Dogal koyulastirici, fermentasyon urunu.",                      "EWG: 1"),
    "carbomer":                       ("Karbomer",                   "güvenli",       "Koyulastirici ajan, dusuk riskli.",                             "EWG: 1"),
    "cetyl alcohol":                  ("Setil Alkol",                "güvenli",       "Yagla alkol; nemlendirici, kurutucu degil.",                    "EWG: 1"),
    "cetearyl alcohol":               ("Setearil Alkol",             "güvenli",       "Emollient ve koyulastirici, cilt dostu.",                       "EWG: 1"),
    "stearyl alcohol":                ("Stearil Alkol",              "güvenli",       "Yagla alkol, emollient.",                                       "EWG: 1"),
    "stearic acid":                   ("Stearik Asit",               "güvenli",       "Dogal yag asidi, emollient.",                                   "EWG: 1"),
    "palmitic acid":                  ("Palmitik Asit",              "güvenli",       "Dogal yag asidi.",                                              "EWG: 1"),
    "cera alba":                      ("Ari Balmumu",                "güvenli",       "Dogal balmumu, emollient ve koruyucu.",                         "EWG: 1"),
    "beeswax":                        ("Ari Balmumu",                "güvenli",       "Dogal balmumu, emollient ve koruyucu.",                         "EWG: 1"),
    "carnauba wax":                   ("Carnauba Balmumu",           "güvenli",       "Bitkisel balmumu.",                                             "EWG: 1"),
    "copernicia cerifera cera":       ("Carnauba Balmumu",           "güvenli",       "Bitkisel balmumu.",                                             "EWG: 1"),
    "sodium pca":                     ("Sodyum PCA",                 "güvenli",       "Dogal nemlendiricinin (NMF) bileseni.",                         "EWG: 1"),
    "camellia sinensis leaf extract": ("Yesil Cay Ekstresi",         "güvenli",       "Antioksidan zengini bitkisel ekstrakt.",                        "EWG: 1"),
    "matricaria flower extract":      ("Papatya Ekstresi",           "güvenli",       "Yatistirici, anti-inflamatuvar.",                               "EWG: 1"),
    "caffeine":                       ("Kafein",                     "güvenli",       "Goz alti morluklarini azaltir, antioksidan.",                   "EWG: 1"),
    "ubiquinone":                     ("Koenzim Q10",                "güvenli",       "Guclu antioksidan, hucre yenilemeyi destekler.",                "EWG: 1"),
    "bakuchiol":                      ("Bakuchiol",                  "güvenli",       "Retinol benzeri etki, bitkisel kaynak, gebelikte guvenli.",     "EWG: 1"),
    "bisabolol":                      ("Bisabolol",                  "güvenli",       "Papatya kaynakli, yatistirici ve anti-inflamatuvar.",           "EWG: 1"),
    "beta-glucan":                    ("Beta Glukan",                "güvenli",       "Bagisiklik destekleyici, nemlendirici.",                        "EWG: 1"),
    "centella asiatica extract":      ("Centella Asiatica",          "güvenli",       "Yara iyilestirici, yatistirici.",                               "EWG: 1"),
    "madecassoside":                  ("Madecassoside",              "güvenli",       "Centella'dan elde edilen yatistirici bilesik.",                 "EWG: 1"),
    "glycyrrhiza glabra root extract":("Meyan Koku Ekstresi",        "güvenli",       "Aydinlatici ve anti-inflamatuvar.",                             "EWG: 1-2"),
    "dipotassium glycyrrhizate":      ("Dipotasyum Glisirizat",      "güvenli",       "Meyan koku bileseni, yatistirici.",                             "EWG: 1"),
    "resveratrol":                    ("Resveratrol",                "güvenli",       "Guclu antioksidan, anti-aging.",                                "EWG: 1"),
    "ferulic acid":                   ("Ferulik Asit",               "güvenli",       "Antioksidan, C ve E vitaminini stabilize eder.",                "EWG: 1"),
    "azelaic acid":                   ("Azelaik Asit",               "güvenli",       "Akne ve hiperpigmentasyon karsiti.",                            "EWG: 1"),
    "lactic acid":                    ("Laktik Asit",                "güvenli",       "Hafif AHA; dusuk konsantrasyonda guvenli.",                     "EWG: 1-2"),
    "citric acid":                    ("Sitrik Asit",                "güvenli",       "pH dengeleyici, antioksidan.",                                  "EWG: 1"),
    "sodium citrate":                 ("Sodyum Sitrat",              "güvenli",       "pH tamponlayici.",                                              "EWG: 1"),
    "disodium edta":                  ("Disodyum EDTA",              "güvenli",       "Selat ajani, urun stabilitesini arttirir.",                     "EWG: 1-2"),
    "glyceryl stearate":              ("Gliseril Stearat",           "güvenli",       "Bitkisel emulgator.",                                           "EWG: 1"),
    "lecithin":                       ("Lesitin",                    "güvenli",       "Soya veya yumurtadan elde edilen emollient.",                   "EWG: 1"),
    "cholesterol":                    ("Kolesterol",                 "güvenli",       "Cilt bariyerini onarir.",                                       "EWG: 1"),
    "sodium lactate":                 ("Sodyum Laktat",              "güvenli",       "Dogal nemlendirici faktor (NMF) bileseni.",                     "EWG: 1"),
    "arbutin":                        ("Arbutin",                    "güvenli",       "Bitkisel aydinlatici, hidrokinonun guvenli alternatifi.",       "EWG: 1-2"),
    "tranexamic acid":                ("Traneksamik Asit",           "güvenli",       "Hiperpigmentasyon karsiti.",                                    "EWG: 1"),
    "hydrolyzed collagen":            ("Hidrolize Kollajen",         "güvenli",       "Nem tutucu protein bileseni.",                                  "EWG: 1"),
    "hydrolyzed keratin":             ("Hidrolize Keratin",          "güvenli",       "Sac onarimi icin protein.",                                     "EWG: 1"),
    "silk amino acids":               ("Ipek Amino Asitleri",        "güvenli",       "Sac ve cilt icin koruyucu protein.",                            "EWG: 1"),
    "sorbitol":                       ("Sorbitol",                   "güvenli",       "Seker kaynakli nemlendirici.",                                  "EWG: 1"),
    "ceramide np":                    ("Seramid NP",                 "güvenli",       "Cilt bariyerini onarir, lipid yapisini destekler.",             "EWG: 1"),
    "ceramide ap":                    ("Seramid AP",                 "güvenli",       "Cilt bariyerini onarir.",                                       "EWG: 1"),
    "ceramide eop":                   ("Seramid EOP",                "güvenli",       "Cilt bariyerini onarir.",                                       "EWG: 1"),
    "ceramide ng":                    ("Seramid NG",                 "güvenli",       "Cilt bariyerini onarir.",                                       "EWG: 1"),

    # ── Glikoller ve Polioller ──
    "pentylene glycol":               ("Pentilen Glikol",             "güvenli",       "Nemlendirici ve antimikrobiyal destekleyici; iyi tolere edilir.",  "EWG: 1"),
    "1,2-pentanediol":                ("1,2-Pentandiol",              "güvenli",       "Pentilen glikol ile esanlamli; nemlendirici.",                     "EWG: 1"),
    "caprylyl glycol":                ("Kaprilil Glikol",             "güvenli",       "Nemlendirici ve antimikrobiyal destekleyici.",                     "EWG: 1"),
    "1,2-hexanediol":                 ("1,2-Hekzandiol",             "güvenli",       "Nemlendirici ve koruyucu destekleyici.",                           "EWG: 1"),
    "mannitol":                       ("Mannitol",                    "güvenli",       "Seker alkolü; nemlendirici ve antioksidan.",                       "EWG: 1"),
    "erythritol":                     ("Eritritol",                   "güvenli",       "Seker alkolü; nemlendirici.",                                      "EWG: 1"),
    "xylitol":                        ("Ksilotol",                    "güvenli",       "Seker alkolü; nemlendirici, prebiyotik etki.",                     "EWG: 1"),
    "inositol":                       ("Inositol",                    "güvenli",       "B vitamini benzeri bilesik; hücre membranini destekler.",          "EWG: 1"),
    "betaine":                        ("Betain",                      "güvenli",       "Seker pancarindan elde edilen güçlü nemlendirici.",                "EWG: 1"),
    "polyglycerin-3":                 ("Poligliserin-3",              "güvenli",       "Bitkisel kaynakli nemlendirici emülgatör.",                        "EWG: 1"),
    "polyglycerin-6":                 ("Poligliserin-6",              "güvenli",       "Bitkisel kaynakli emülgatör.",                                     "EWG: 1"),

    # ── Hiyalüronik Asit Türevleri ──
    "potassium hyaluronate":          ("Potasyum Hiyalüronat",        "güvenli",       "HA'nin potasyum tuzu; nemlendirici.",                              "EWG: 1"),
    "calcium sodium hyaluronate":     ("Kalsiyum Sodyum Hiyalüronat", "güvenli",       "Cok molekül agirlikli HA karisimi; derin nemlendirme.",           "EWG: 1"),
    "hydrolyzed hyaluronic acid":     ("Hidrolize Hiyalüronik Asit",  "güvenli",       "Kücük parçali HA; deri icinе daha derin nüfuz eder.",             "EWG: 1"),
    "acetyl glucosamine":             ("Asetil Glükozamin",           "güvenli",       "HA sentezini destekler, hafif eksfolyan.",                         "EWG: 1"),

    # ── Glikozaminoglikanlar ve Matriks Proteinleri ──
    "hydrolyzed glycosaminoglycans":  ("Hidrolize Glikozaminoglikan", "güvenli",       "Deri matriks bileseni; nem baglar ve elastikiyeti destekler.",    "EWG: 1"),
    "chondroitin sulfate":            ("Kondroitin Sülfat",           "güvenli",       "Glikozaminoglikan; nem tutma ve bariyer onarimi.",                 "EWG: 1"),
    "dermatan sulfate":               ("Dermatan Sülfat",             "güvenli",       "Deri yapisi bileseni; nemlendirici.",                              "EWG: 1"),
    "hydrolyzed elastin":             ("Hidrolize Elastin",           "güvenli",       "Deri esnekligini destekleyen protein.",                            "EWG: 1"),
    "fibronectin":                    ("Fibronektin",                  "güvenli",       "Hücre yapisayimi destekleyen protein.",                            "EWG: 1"),

    # ── Proteinler ve Amino Asitler ──
    "hydrolyzed wheat protein":       ("Hidrolize Bugday Proteini",   "güvenli",       "Sac ve cilt icin kondisyoner protein.",                            "EWG: 1"),
    "hydrolyzed soy protein":         ("Hidrolize Soya Proteini",     "güvenli",       "Nemlendirici ve kondisyoner protein.",                             "EWG: 1"),
    "hydrolyzed oat protein":         ("Hidrolize Yulaf Proteini",    "güvenli",       "Yatistirici ve kondisyoner protein.",                              "EWG: 1"),
    "hydrolyzed rice protein":        ("Hidrolize Pirinc Proteini",   "güvenli",       "Sac icin ince film olusturan protein.",                            "EWG: 1"),
    "hydrolyzed corn protein":        ("Hidrolize Misir Proteini",    "güvenli",       "Film olusturucu kondisyoner protein.",                             "EWG: 1"),
    "glycine":                        ("Glisin",                      "güvenli",       "En basit amino asit; cilt kondisyoner.",                           "EWG: 1"),
    "arginine":                       ("Arjinin",                     "güvenli",       "Amino asit; sac ve cilt icin kondisyoner.",                        "EWG: 1"),
    "proline":                        ("Prolin",                      "güvenli",       "Kolajen sentezi icin gerekli amino asit.",                         "EWG: 1"),
    "serine":                         ("Serin",                       "güvenli",       "Dogal nem tutma faktorü bileseni (NMF).",                          "EWG: 1"),
    "threonine":                      ("Treonin",                     "güvenli",       "Kolajen ve elastin sentezi destekler.",                            "EWG: 1"),
    "lysine":                         ("Lizin",                       "güvenli",       "Esansiyel amino asit; kolajen sentezi icin.",                      "EWG: 1"),
    "glutamine":                      ("Glutamin",                    "güvenli",       "Amino asit; hücre yenilenmesini destekler.",                       "EWG: 1"),
    "cysteine":                       ("Sistein",                     "güvenli",       "Kükürt içeren amino asit; saç disülfid baglarini güçlendirir.",   "EWG: 1"),
    "methionine":                     ("Metionin",                    "güvenli",       "Esansiyel amino asit; antioksidan.",                               "EWG: 1"),

    # ── Peptitler ──
    "palmitoyl tripeptide-1":         ("Palmitoil Tripeptit-1",       "güvenli",       "Kolajen sentezini uyarici anti-aging peptit.",                     "EWG: 1"),
    "palmitoyl tetrapeptide-7":       ("Palmitoil Tetrapeptit-7",     "güvenli",       "Anti-inflamatuvar ve anti-aging peptit.",                          "EWG: 1"),
    "palmitoyl hexapeptide-12":       ("Palmitoil Heksapeptit-12",    "güvenli",       "Cilt sikistirici ve yenileyici peptit.",                           "EWG: 1"),
    "acetyl hexapeptide-3":           ("Asetil Heksapeptit-3 (Argireline)", "güvenli", "Kas gevsetici etki, kirisiliklari azaltir.",                       "EWG: 1"),
    "acetyl hexapeptide-8":           ("Asetil Heksapeptit-8",        "güvenli",       "Kirisiliklari azaltici mimik peptiti.",                            "EWG: 1"),
    "copper tripeptide-1":            ("Bakir Tripeptit-1 (GHK-Cu)",  "güvenli",       "Yara iyilestirici ve kolajen uyarici peptit.",                     "EWG: 1"),
    "tripeptide-1":                   ("Tripeptit-1",                  "güvenli",       "Kolajen sentezi destekleyici peptit.",                             "EWG: 1"),
    "dipeptide-2":                    ("Dipeptit-2",                   "güvenli",       "Goz alti sisliklerini azaltici peptit.",                           "EWG: 1"),

    # ── PHA ve Hafif Asitler ──
    "gluconolactone":                 ("Glukonolakton (PHA)",          "güvenli",       "PHA sinifi; nazik eksfolyan, nemlendirici.",                       "EWG: 1"),
    "lactobionic acid":               ("Laktobiyonik Asit (PHA)",      "güvenli",       "PHA sinifi; anti-aging ve antioksidan.",                           "EWG: 1"),
    "mandelic acid":                  ("Mandal Asit",                  "güvenli",       "Buyük moleküllü AHA; hassas ciltler icin nazik.",                  "EWG: 2"),
    "tartaric acid":                  ("Tartarik Asit",                "güvenli",       "Dogal AHA; cilt dokusu iyilestirici.",                             "EWG: 1"),
    "malic acid":                     ("Malik Asit",                   "güvenli",       "Elmadan elde edilen AHA; cilt parlakligi.",                        "EWG: 1"),
    "phytic acid":                    ("Fitik Asit",                   "güvenli",       "Dogal antioksidan ve chelating ajan.",                             "EWG: 1"),
    "polyglutamic acid":              ("Poliglütamik Asit",            "güvenli",       "HA'dan 10x guclu nemlendirici; Japon kozmetik bileseni.",         "EWG: 1"),

    # ── Yag Asitleri ──
    "linoleic acid":                  ("Linoleik Asit (Omega-6)",      "güvenli",       "Esansiyel yag asidi; bariyer onarimi.",                            "EWG: 1"),
    "oleic acid":                     ("Oleik Asit (Omega-9)",         "güvenli",       "Deri gecirgenligi artirici ve nemlendirici.",                      "EWG: 1"),
    "lauric acid":                    ("Laurik Asit",                  "güvenli",       "Hindistancevizi kaynakli; antimikrobiyal.",                        "EWG: 1"),
    "myristic acid":                  ("Miristik Asit",                "güvenli",       "Dogal yag asidi, emollient.",                                      "EWG: 1"),
    "behenic acid":                   ("Behehik Asit",                 "güvenli",       "Sac cilasini artiran uzun zincirli yag asidi.",                   "EWG: 1"),
    "caprylic acid":                  ("Kaprilik Asit",                "güvenli",       "Antimikrobiyal ve emollient.",                                     "EWG: 1"),

    # ── Emollient Esterler ──
    "ethylhexyl stearate":            ("Etilheksil Stearat",           "güvenli",       "Hafif emollient ester.",                                           "EWG: 1"),
    "dicaprylyl carbonate":           ("Dikaprilil Karbonat",          "güvenli",       "Ultra hafif emollient, mat bitisl olusturur.",                     "EWG: 1"),
    "triethylhexanoin":               ("Trietilheksanoin",             "güvenli",       "Yapay trigliserit; hafif emollient.",                              "EWG: 1"),
    "c12-15 alkyl benzoate":          ("C12-15 Alkil Benzoat",         "güvenli",       "Hafif ve kurumsuz hissettiren emollient.",                         "EWG: 1"),
    "ethylhexyl palmitate":           ("Etilheksil Palmitat",          "güvenli",       "Hafif emollient ester.",                                           "EWG: 1"),
    "octyldodecanol":                 ("Oktilddodekanol",              "güvenli",       "Yüksek mol. ag. yag alkolü; kremsi hissettiren emollient.",       "EWG: 1"),
    "jojoba esters":                  ("Jojoba Esterleri",             "güvenli",       "Jojoba yagindan elde edilen sintetik mum.",                        "EWG: 1"),
    "hydrogenated jojoba oil":        ("Hidrojene Jojoba Yagi",        "güvenli",       "Sertlestirilmis jojoba yagi; film olusturucu.",                    "EWG: 1"),
    "ethylhexyl cocoate":             ("Etilheksil Kokoat",            "güvenli",       "Hindistancevizi kaynakli hafif emollient.",                        "EWG: 1"),
    "cetyl palmitate":                ("Setil Palmitat",               "güvenli",       "Bitkisel mum; formul yapisini güçlendirir.",                       "EWG: 1"),
    "glyceryl caprylate":             ("Gliseril Kaprilat",            "güvenli",       "Emollient ve dogal antimikrobiyal destekleyici.",                  "EWG: 1"),
    "glyceryl caprate":               ("Gliseril Kaprat",              "güvenli",       "Emollient ve antimikrobiyal destekleyici.",                        "EWG: 1"),
    "isononyl isononanoate":          ("Izonnonil Izonnonanoat",       "güvenli",       "Hafif ve kurumsuz hissettiren emollient.",                         "EWG: 1"),
    "diisopropyl sebacate":           ("Diizopropil Sebasat",          "güvenli",       "Hafif emollient.",                                                 "EWG: 1"),

    # ── Emülgatörler ──
    "polysorbate 20":                 ("Polisorbat 20",                "güvenli",       "Hafif noniyonik emülgatör.",                                       "EWG: 1"),
    "polysorbate 60":                 ("Polisorbat 60",                "güvenli",       "Noniyonik emülgatör.",                                             "EWG: 1"),
    "polysorbate 80":                 ("Polisorbat 80",                "güvenli",       "Yaygin noniyonik emülgatör.",                                      "EWG: 1"),
    "sorbitan olivate":               ("Sorbit Olivat",                "güvenli",       "Zeytin yagindan elde edilen dogal emülgatör.",                     "EWG: 1"),
    "sorbitan stearate":              ("Sorbit Stearat",               "güvenli",       "Noniyonik emülgatör.",                                             "EWG: 1"),
    "sucrose stearate":               ("Sükroz Stearat",               "güvenli",       "Seker bazli dogal emülgatör.",                                     "EWG: 1"),
    "sucrose palmitate":              ("Sükroz Palmitat",              "güvenli",       "Seker bazli dogal emülgatör.",                                     "EWG: 1"),
    "sodium stearoyl lactylate":      ("Sodyum Stearoil Laktilat",    "güvenli",       "Gida onaylı bitkisel emülgatör.",                                  "EWG: 1"),
    "behentrimonium methosulfate":    ("Behenitrimoniyum Metosülfat", "güvenli",       "Sac kondisyoner; kloride kiyasla daha nazik.",                     "EWG: 1-2"),

    # ── Kalınlastirici/Reoloji Düzenleyiciler ──
    "hydroxyethylcellulose":          ("Hidroksietilselüloz",          "güvenli",       "Dogal polimer; koyulastirici.",                                    "EWG: 1"),
    "hydroxypropyl methylcellulose":  ("Hidroksipropil Metilselüloz",  "güvenli",       "Film olusturucu ve koyulastirici.",                                "EWG: 1"),
    "sodium carboxymethylcellulose":  ("Karboksimetilselüloz",         "güvenli",       "Selüloz türevidir; koyulastirici.",                                "EWG: 1"),
    "methylcellulose":                ("Metilselüloz",                  "güvenli",       "Selüloz eterinden elde edilen koyulastirici.",                     "EWG: 1"),
    "guar gum":                       ("Guar Sakizi",                  "güvenli",       "Baklagil bitkisinden elde edilen dogal koyulastirici.",            "EWG: 1"),
    "locust bean gum":                ("Keciboynuzu Sakizi",           "güvenli",       "Dogal koyulastirici ve stabilizer.",                               "EWG: 1"),
    "microcrystalline cellulose":     ("Mikrokristal Selüloz",         "güvenli",       "Dogal polimer; koyulastirici ve opaslastrici.",                    "EWG: 1"),
    "silica":                         ("Silika",                       "güvenli",       "Mineral bazli absorban ve mat bitisl verir.",                      "EWG: 1"),
    "kaolin":                         ("Kaolin (Beyaz Kil)",           "güvenli",       "Dogal kil minerali; soyucu ve absorban.",                          "EWG: 1"),
    "bentonite":                      ("Bentonit Kil",                 "güvenli",       "Dogal mineral kil; detoksifiye edici.",                            "EWG: 1"),
    "acrylates crosspolymer":         ("Akrilatlar Krosspolimer",      "güvenli",       "Sentetik koyulastirici; hafif yapida.",                            "EWG: 1"),
    "sodium polyacrylate":            ("Sodyum Poliakrilit",           "güvenli",       "Süper absorban polimer; jel olusturucu.",                          "EWG: 1"),
    "hydroxyethyl acrylate/sodium acryloyldimethyl taurate copolymer": ("Akrilit/Taurat Kopolimer", "güvenli", "Hafif dokuya sahip jel olusturucu.", "EWG: 1"),

    # ── Mineral Pigmentler ──
    "ci 77891":                       ("Titanyum Dioksit (CI 77891)",  "güvenli",       "Beyaz mineral pigmenti; opak renk verir.",                         "EC 1223/2009 Annex IV"),
    "ci 77491":                       ("Demir Oksit Kirmizi (CI 77491)","güvenli",      "Dogal mineral pigmenti; cilt rengine benzer ton.",                 "EC 1223/2009 Annex IV"),
    "ci 77492":                       ("Demir Oksit Sari (CI 77492)",  "güvenli",       "Dogal mineral pigmenti.",                                          "EC 1223/2009 Annex IV"),
    "ci 77499":                       ("Demir Oksit Siyah (CI 77499)", "güvenli",       "Dogal mineral pigmenti.",                                          "EC 1223/2009 Annex IV"),
    "ci 77007":                       ("Ultramarin Mavi (CI 77007)",   "güvenli",       "Sentetik mineral pigmenti.",                                       "EC 1223/2009 Annex IV"),
    "ci 77019":                       ("Mika (CI 77019)",              "güvenli",       "Dogal mineral; parlaklık saglar.",                                  "EC 1223/2009 Annex IV"),
    "mica":                           ("Mika",                         "güvenli",       "Dogal mineral pigmenti; parlaklık saglar.",                         "EC 1223/2009 Annex IV"),
    "calcium carbonate":              ("Kalsiyum Karbonat",            "güvenli",       "Mineral dolgu maddesi; beyazlatici.",                              "EWG: 1"),
    "magnesium carbonate":            ("Magnezyum Karbonat",           "güvenli",       "Mineral absorban ve pH düzenleyici.",                              "EWG: 1"),

    # ── Bitkisel Özsu/Su/Ekstraktlar ──
    "rosa damascena flower water":    ("Gül Özsuyu",                   "güvenli",       "Yatistirici ve tonik özellikleri olan gül çiçeği suyudur.",       "EWG: 1"),
    "lavandula angustifolia flower water": ("Lavanta Özsuyu",          "güvenli",       "Yatistirici ve hafif antiseptik bitki suyudur.",                   "EWG: 1"),
    "lavandula angustifolia extract": ("Lavanta Ekstresi",             "güvenli",       "Yatistirici ve aromatik bitkisel ekstrakt.",                       "EWG: 1"),
    "calendula officinalis extract":  ("Kadife Cicegi Ekstresi",       "güvenli",       "Yatistirici ve anti-inflamatuvar bitkisel ekstrakt.",              "EWG: 1"),
    "echinacea purpurea extract":     ("Ekinezya Ekstresi",            "güvenli",       "Bagisiklik destekleyici ve yatistirici.",                           "EWG: 1"),
    "salvia officinalis extract":     ("Adacayi Ekstresi",             "güvenli",       "Antioksidan ve astringent bitkisel ekstrakt.",                     "EWG: 1"),
    "rosmarinus officinalis extract": ("Biberiye Ekstresi",            "güvenli",       "Antioksidan ve canlandirici bitkisel ekstrakt.",                   "EWG: 1"),
    "thymus vulgaris extract":        ("Kekik Ekstresi",               "güvenli",       "Antimikrobiyal ve antioksidan bitkisel ekstrakt.",                 "EWG: 1"),
    "chamomilla recutita extract":    ("Alman Papatyasi Ekstresi",     "güvenli",       "Azulen icerir; güçlü anti-inflamatuvar.",                          "EWG: 1"),
    "saccharomyces ferment filtrate": ("Maya Ferment Filtresi",        "güvenli",       "Fermentasyon yoluyla üretilen cilt yenileme bileseni.",            "EWG: 1"),
    "lactobacillus ferment":          ("Lactobacillus Ferment",        "güvenli",       "Probiyotik ferment; cilt mikrobiyomunu destekler.",                "EWG: 1"),
    "bifida ferment lysate":          ("Bifida Ferment Lizat",         "güvenli",       "Probiyotik bazli bariyer onarici bileseni.",                      "EWG: 1"),
    "galactomyces ferment filtrate":  ("Galaktomises Ferment Filtresi","güvenli",       "Japon kozmetik bileseni; pori küçültücü ve aydinlatici.",          "EWG: 1"),
    "sea water":                      ("Deniz Suyu",                   "güvenli",       "Mineral zengini; cilt dengesini destekler.",                        "EWG: 1"),
    "thermal water":                  ("Termal Su",                    "güvenli",       "Mineral zengini; yatistirici ve antioksidan.",                     "EWG: 1"),
    "avena sativa kernel extract":    ("Yulaf Ekstresi",               "güvenli",       "Yatistirici ve anti-kasinti bileseni.",                            "EWG: 1"),
    "avena sativa kernel flour":      ("Yulaf Unu",                    "güvenli",       "Yatistirici ve kabarcklik giderici.",                              "EWG: 1"),
    "oat kernel extract":             ("Yulaf Kernel Ekstresi",        "güvenli",       "Duyarli ciltler icin yatistirici.",                                "EWG: 1"),
    "panax ginseng root extract":     ("Kore Ginsengi Ekstresi",       "güvenli",       "Antioksidan ve canlandirici adaptogen.",                           "EWG: 1"),
    "coffea arabica seed extract":    ("Kahve Tohumun Ekstresi",       "güvenli",       "Antioksidan; kafeince zengin.",                                    "EWG: 1"),
    "vitis vinifera seed extract":    ("Üzüm Cekirdegi Ekstresi",      "güvenli",       "Güçlü OPC antioksidanlari icerir.",                                "EWG: 1"),
    "hippophae rhamnoides fruit oil": ("Deniz Üzümü (Meyan Yagi)",     "güvenli",       "Omega-7 zengini; onarici ve besleyici yag.",                      "EWG: 1"),
    "squalene":                       ("Skualen",                      "güvenli",       "Zeytinden elde edilen; skualanin öncülü.",                         "EWG: 1"),
    "evening primrose oil":           ("Çuha Cicegi Yagi",             "güvenli",       "Gamma-linolenik asit zengini; anti-inflamatuvar.",                 "EWG: 1"),
    "oenothera biennis oil":          ("Çuha Cicegi Yagi",             "güvenli",       "GLA zengini; anti-inflamatuvar.",                                  "EWG: 1"),
    "borage seed oil":                ("Hodan Tohum Yagi",             "güvenli",       "En yüksek GLA kaynagi; iltihap karsiti.",                          "EWG: 1"),
    "sea buckthorn oil":              ("Deniz Üzümü Yagi",             "güvenli",       "Omega-7 ve karotenoid zengini.",                                   "EWG: 1"),
    "hemp seed oil":                  ("Kenevir Tohum Yagi",           "güvenli",       "Mükemmel omega 3/6 orani; bariyer destekleyici.",                  "EWG: 1"),
    "cannabis sativa seed oil":       ("Kenevir Tohum Yagi",           "güvenli",       "Omega 3/6 dengeli; anti-inflamatuvar.",                            "EWG: 1"),
    "marula oil":                     ("Marula Yagi",                  "güvenli",       "Oleik asit zengini; çabuk emilen hafif yag.",                     "EWG: 1"),
    "baobab seed oil":                ("Baobab Tohum Yagi",            "güvenli",       "A, D, E vitamini zengini; onarici yag.",                          "EWG: 1"),
    "moringa oleifera seed oil":      ("Moringa Tohum Yagi",           "güvenli",       "Antioksidan ve anti-inflamatuvar.",                                "EWG: 1"),
    "meadowfoam seed oil":            ("Çayir Köpügü Tohum Yagi",      "güvenli",       "Son derece stabil; diger yaglarla ömrünü uzatir.",                "EWG: 1"),

    # ── Vitaminler ve Türevleri ──
    "pyridoxine hcl":                 ("Piridoksin HCl (B6 Vitamini)", "güvenli",       "Cilt kondisyoneri ve sebum dengeleyici.",                          "EWG: 1"),
    "riboflavin":                     ("Riboflavin (B2 Vitamini)",     "güvenli",       "Sarı pigment; antioksidan.",                                       "EWG: 1"),
    "thiamine hcl":                   ("Tiamin HCl (B1 Vitamini)",     "güvenli",       "Hücre enerji metabolizmasini destekler.",                          "EWG: 1"),
    "biotin":                         ("Biotin (B7 Vitamini)",         "güvenli",       "Keratini güçlendirir; saç ve tirnak icin.",                       "EWG: 1"),
    "folic acid":                     ("Folik Asit (B9 Vitamini)",     "güvenli",       "Hücre yenilenmesini destekler.",                                   "EWG: 1"),
    "vitamin k":                      ("K Vitamini",                   "güvenli",       "Kirpeklik azaltici; pil hastalar icin.",                           "EWG: 1"),
    "phylloquinone":                  ("Filokinon (K1 Vitamini)",      "güvenli",       "Göz alti morluklarini ve kirpekligi azaltir.",                    "EWG: 1"),
    "menaquinone-7":                  ("Menakinon-7 (K2 Vitamini)",    "güvenli",       "Anti-aging; cilt elastikiyetini destekler.",                       "EWG: 1"),
    "magnesium ascorbyl phosphate":   ("Magnezyum Askorbil Fosfat",    "güvenli",       "Stabil C vitamini türevidir; aydinlatici.",                        "EWG: 1"),
    "sodium ascorbate":               ("Sodyum Askorbat",              "güvenli",       "Stabil C vitamini türevidir.",                                     "EWG: 1"),
    "ascorbyl tetraisopalmitate":     ("Askorbil Tetraizopalmitatı",   "güvenli",       "Yag bazli, stabil C vitamini türevidir.",                          "EWG: 1"),
    "3-o-ethyl ascorbic acid":        ("3-O-Etil Askorbik Asit",       "güvenli",       "Stabil ve etkili C vitamini türevidir.",                           "EWG: 1"),
    "zinc gluconate":                 ("Cinko Glukonat",               "güvenli",       "Akne karsiti ve sebum dengeleyici.",                               "EWG: 1"),
    "copper gluconate":               ("Bakir Glukonat",               "güvenli",       "Kolajen sentezini destekler.",                                     "EWG: 1"),
    "manganese gluconate":            ("Mangan Glukonat",              "güvenli",       "Antioksidan enzim kofaktörü.",                                     "EWG: 1"),
    "magnesium sulfate":              ("Magnezyum Sulfat (Epsom Tuzu)","güvenli",       "Cilt dokusunu yümusaklaştirır.",                                   "EWG: 1"),
    "magnesium chloride":             ("Magnezyum Klorür",             "güvenli",       "Dogal mineral tuzu; cilt kondisyoneri.",                           "EWG: 1"),
    "calcium pantothenate":           ("Kalsiyum Pantotenat (B5)",     "güvenli",       "Panthenol öncülü; onarici.",                                      "EWG: 1"),
    "zinc pyrithione":                ("Cinko Pirition",               "güvenli",       "Antifungal; kepek karsiti samplerin aktif maddesi.",              "EWG: 1-2"),

    # ── Yüzey Aktif Maddeler (Nazik) ──
    "sodium cocoyl glutamate":        ("Sodyum Kokoil Glutamat",       "güvenli",       "Amino asit türevli nazik yüzey aktif madde.",                      "EWG: 1"),
    "disodium cocoyl glutamate":      ("Disodyum Kokoil Glutamat",     "güvenli",       "Amino asit türevli nazik temizleyici.",                            "EWG: 1"),
    "sodium lauroyl glutamate":       ("Sodyum Lauroil Glutamat",      "güvenli",       "Nazik amino asit bazli temizleyici.",                              "EWG: 1"),
    "potassium cocoyl glycinate":     ("Potasyum Kokoil Glisinit",     "güvenli",       "Amino asit bazli nazik temizleyici.",                              "EWG: 1"),
    "sodium cocoyl glycinate":        ("Sodyum Kokoil Glisinit",       "güvenli",       "Amino asit bazli nazik temizleyici.",                              "EWG: 1"),
    "decyl glucoside":                ("Desil Glikosit",               "güvenli",       "Seker bazli nazik ve biyoparçalanabilir temizleyici.",             "EWG: 1"),
    "coco glucoside":                 ("Koko Glikosit",                "güvenli",       "Hindistancevizi ve seker bazli nazik temizleyici.",                "EWG: 1"),
    "lauryl glucoside":               ("Lauril Glikosit",              "güvenli",       "Seker bazli nazik temizleyici.",                                   "EWG: 1"),
    "caprylyl/capryl glucoside":      ("Kaprilil/Kapril Glikosit",     "güvenli",       "Seker bazli ultra nazik temizleyici.",                             "EWG: 1"),
    "sodium cocoyl isethionate":      ("Sodyum Kokoil Izethyionat",    "güvenli",       "Çok nazik protein bazli temizleyici; bebe ürünlerinde kullanılır.","EWG: 1"),
    "disodium lauryl sulfosuccinate": ("Disodyum Lauril Sulfosüksinat","güvenli",       "SLES'e nazaran cok daha nazik temizleyici.",                       "EWG: 1"),
    "sodium methyl cocoyl taurate":   ("Sodyum Kokoil Taurate",        "güvenli",       "Amino asit türevli nazik yüzey aktif madde.",                      "EWG: 1"),

    # ── Diğer Güvenli Bileşikler ──
    "aluminum starch octenylsuccinate": ("Alüminyum Nisasta",          "güvenli",       "Absorban pudra bileşeni.",                                         "EWG: 1"),
    "polyisobutene":                  ("Poliizobutenez",               "güvenli",       "Hafif film olusturucu emollient.",                                 "EWG: 1"),
    "hydrogenated polyisobutene":     ("Hidrojene Poliizobutenez",     "güvenli",       "Hafif ve sentetik emollient.",                                     "EWG: 1"),
    "squalane":                       ("Skualan",                      "güvenli",       "Zeytinden elde edilen hafif emollient.",                           "EWG: 1"),
    "sodium chloride":                ("Sodyum Klorür (Tuz)",          "güvenli",       "Koyulastirici ve doku düzenleyici.",                               "EWG: 1"),
    "trisodium ethylenediamine disuccinate": ("Trisodyum EDDS",        "güvenli",       "Biyoparçalanabilir chelating ajan.",                               "EWG: 1"),
    "tetrasodium edta":               ("Tetrasodyum EDTA",             "güvenli",       "Chelating ajan; ürün stabilitesini destekler.",                    "EWG: 1-2"),
    "corn starch":                    ("Misir Nisastası",              "güvenli",       "Absorban; dogal pudra bileseni.",                                  "EWG: 1"),
    "rice starch":                    ("Pirinc Nisastasi",             "güvenli",       "Absorban ve mat bitisl verici pudra.",                             "EWG: 1"),
    "tapioca starch":                 ("Tapyoka Nisastasi",            "güvenli",       "Absorban; dokusallastirici pudra.",                                "EWG: 1"),
    "ectoin":                         ("Ektoin",                       "güvenli",       "Mikroorganizmadan elde edilen güçlü nemlendirici ve koruyucu.",    "EWG: 1"),
    "tremella fuciformis extract":    ("Kar Mantari Ekstresi",         "güvenli",       "HA gibi nem tutan bitkisel polisakkart.",                          "EWG: 1"),
    "centella asiatica leaf water":   ("Centella Asiatica Yaprak Suyu","güvenli",       "Yatistirici ve onarici bitkisel su.",                             "EWG: 1"),
    "natto gum":                      ("Natto Gum (Gamma-PGA)",        "güvenli",       "Japon fermente soyadan elde edilen nemlendirici.",                 "EWG: 1"),
    "sodium pca":                     ("Sodyum PCA",                   "güvenli",       "Dogal nem tutma faktörü bileseni.",                                "EWG: 1"),

    # ══ DİKKATLİ KULLAN ══
    "sodium laureth sulfate":         ("Sodyum Laureth Sulfat (SLES)","dikkatli kullan","Tahris potansiyeli; hassas ciltte reaksiyon gostegebilir.",  "EWG: 3"),
    "sodium lauryl sulfate":          ("Sodyum Lauril Sulfat (SLS)", "dikkatli kullan", "Guclu yuzey aktif madde; cilt bariyerini bozabilir.",        "EWG: 4"),
    "ammonium laureth sulfate":       ("Amonyum Laureth Sulfat",     "dikkatli kullan", "Tahris potansiyeli.",                                         "EWG: 3"),
    "ammonium lauryl sulfate":        ("Amonyum Lauril Sulfat",      "dikkatli kullan", "SLS ile benzer profil.",                                      "EWG: 4"),
    "cocamidopropyl betaine":         ("Kokamidinopropil Betain",    "dikkatli kullan", "Alerjik reaksiyon bildirilmis; hafif deterjan.",              "EWG: 4"),
    "phenoxyethanol":                 ("Fenoksietanol",              "dikkatli kullan", "Koruyucu madde; bebeklerde kullanimi kisitli.",               "EWG: 4"),
    "fragrance":                      ("Parfum/Koku",                "dikkatli kullan", "Alerjen potansiyeli olan karisim; icerik bilinmez.",          "EC 1223/2009 Annex III"),
    "parfum":                         ("Parfum",                     "dikkatli kullan", "Alerjen potansiyeli olan karisim; icerik bilinmez.",          "EC 1223/2009 Annex III"),
    "alcohol denat":                  ("Denatüre Alkol",             "dikkatli kullan", "Yuksek konsantrasyonda cilt bariyerini zayiflatabilir.",      "EWG: 5"),
    "denatured alcohol":              ("Denatüre Alkol",             "dikkatli kullan", "Yuksek konsantrasyonda cilt bariyerini zayiflatabilir.",      "EWG: 5"),
    "isopropyl alcohol":              ("Izopropil Alkol",            "dikkatli kullan", "Kurutucu etki; yuksek konsantrasyonda tahris yapabilir.",     "EWG: 3"),
    "ethanol":                        ("Etanol",                     "dikkatli kullan", "Yuksek konsantrasyonda cilt bariyerini bozabilir.",           "EWG: 3"),
    "benzyl alcohol":                 ("Benzil Alkol",               "dikkatli kullan", "Alerjik kontakt dermatit potansiyeli.",                       "EC 1223/2009 Annex III"),
    "salicylic acid":                 ("Salisilik Asit (BHA)",       "dikkatli kullan", "Gebelikte onerilen degil; hassas ciltte tahris yapabilir.",   "EC 1223/2009 Annex III – maks %2"),
    "glycolic acid":                  ("Glikolik Asit (AHA)",        "dikkatli kullan", "Yuksek konstrasyonda tahris yapabilir; gunes hassasiyeti.",   "EWG: 4"),
    "benzoyl peroxide":               ("Benzoil Peroksit",           "dikkatli kullan", "Akne tedavisinde kullanilir; tahris ve beyazlatma yapabilir.","EWG: 5"),
    "propylene glycol":               ("Propilen Glikol",            "dikkatli kullan", "Yuksek miktarda cilt hassasiyetine yol acabilir.",            "EWG: 3"),
    "butylene glycol":                ("Butilen Glikol",             "dikkatli kullan", "Propilen glikol alternatifi; dusuk risk.",                    "EWG: 1-2"),
    "dimethicone":                    ("Dimetikon",                  "dikkatli kullan", "Silikon bazli; gozenekleri tikaabilir.",                      "EWG: 3"),
    "cyclopentasiloxane":             ("Siklopentasiloksan",         "dikkatli kullan", "Biyobirikimli silikon; cevre endisesi.",                      "EWG: 4"),
    "cyclomethicone":                 ("Siklometikon",               "dikkatli kullan", "Biyobirikimli silikon; cevre endisesi.",                      "EWG: 4"),
    "cyclohexasiloxane":              ("Siklohegzasiloksan",         "dikkatli kullan", "Biyobirikimli silikon; cevre endisesi.",                      "EWG: 4"),
    "retinol":                        ("Retinol (A Vitamini)",       "dikkatli kullan", "Etkili anti-aging; gebelikte kullanilmamali, tahris yapabilir.","EC 1223/2009 Annex V"),
    "retinyl palmitate":              ("Retinol Palmitat",           "dikkatli kullan", "Gunes isigiyla reaksiyona girebilir; gebelikte onerilmez.",    "EWG: 6"),
    "limonene":                       ("Limonen",                    "dikkatli kullan", "AB'de listelenen parfum alerjeni.",                           "EC 1223/2009 Annex III"),
    "linalool":                       ("Linalool",                   "dikkatli kullan", "AB'de listelenen parfum alerjeni.",                           "EC 1223/2009 Annex III"),
    "eugenol":                        ("Ojenol",                     "dikkatli kullan", "AB'de listelenen parfum alerjeni; karanfil kaynakli.",        "EC 1223/2009 Annex III"),
    "geraniol":                       ("Geraniol",                   "dikkatli kullan", "AB'de listelenen parfum alerjeni.",                           "EC 1223/2009 Annex III"),
    "citronellol":                    ("Sitronellol",                "dikkatli kullan", "AB'de listelenen parfum alerjeni.",                           "EC 1223/2009 Annex III"),
    "benzyl benzoate":                ("Benzil Benzoat",             "dikkatli kullan", "AB'de listelenen parfum alerjeni.",                           "EC 1223/2009 Annex III"),
    "coumarin":                       ("Kumarin",                    "dikkatli kullan", "AB'de listelenen parfum alerjeni.",                           "EC 1223/2009 Annex III"),
    "homosalate":                     ("Homosilat",                  "dikkatli kullan", "Kimyasal gunes filtresi; hormon bozucu etki susphesl.",       "EWG: 4"),
    "ethylhexyl methoxycinnamate":    ("Etilheksil Metoksisinamat",  "dikkatli kullan", "Kimyasal gunes filtresi; hormon aktivitesi susphesl.",        "EWG: 6"),
    "octinoxate":                     ("Oktinoksat",                 "dikkatli kullan", "Kimyasal gunes filtresi; hormon aktivitesi susphesl.",        "EWG: 6"),
    "avobenzone":                     ("Avobenzon",                  "dikkatli kullan", "Kimyasal gunes filtresi; fotostabil degil.",                  "EWG: 2-3"),
    "bha":                            ("BHA (Butilhidroksianizol)",  "dikkatli kullan", "Antioksidan koruyucu; hormon bozucu etki susphesl.",          "EWG: 4-6"),
    "butylated hydroxyanisole":       ("BHA (Butilhidroksianizol)",  "dikkatli kullan", "Antioksidan koruyucu; hormon bozucu etki susphesl.",          "EWG: 4-6"),
    "bht":                            ("BHT (Butilhidroksitoluen)",  "dikkatli kullan", "Antioksidan koruyucu; yuksek dozda endise verici.",           "EWG: 4"),
    "butylated hydroxytoluene":       ("BHT (Butilhidroksitoluen)",  "dikkatli kullan", "Antioksidan koruyucu; yuksek dozda endise verici.",           "EWG: 4"),
    "hydroquinone":                   ("Hidrokinon",                 "dikkatli kullan", "Aydinlatici; kronik kullanim okronozis riski, AB'de kontrollu.","EC 1223/2009 Annex III – maks %2"),
    "kojic acid":                     ("Kojik Asit",                 "dikkatli kullan", "Mantar kaynakli aydinlatici; bazi ulkelerde kisitli.",        "EWG: 3"),
    "sodium hydroxide":               ("Sodyum Hidroksit",           "dikkatli kullan", "pH ayarlayici; formulde dusuk kalinti kalir.",                "EWG: 3"),
    "potassium hydroxide":            ("Potasyum Hidroksit",         "dikkatli kullan", "pH ayarlayici; formulde dusuk kalinti kalir.",                "EWG: 3"),
    "urea":                           ("Ure",                        "dikkatli kullan", "Keratolotik ve nemlendirici; yuksek konstr. tahris yapabilir.","EWG: 1-2"),
    "oxybenzone":                     ("Oksibenzohn (Benzofenon-3)", "dikkatli kullan", "Kimyasal UV filtresi; hormonal aktivite ve mercan zarari.",   "EWG: 8"),
    "benzophenone-3":                 ("Benzofenon-3",               "dikkatli kullan", "Kimyasal UV filtresi; hormonal aktivite susphesl.",            "EWG: 8"),

    # ── Koruyucular (Dikkatli) ──
    "sodium benzoate":                ("Sodyum Benzoat",             "dikkatli kullan", "Koruyucu; C vitamini ile nitrobenzene dönüsebilir.",           "EWG: 3"),
    "benzoic acid":                   ("Benzoik Asit",               "dikkatli kullan", "Dogal koruyucu madde; hassas ciltte reaksiyon gösterebilir.", "EWG: 2-3"),
    "sorbic acid":                    ("Sorbik Asit",                "dikkatli kullan", "Dogal koruyucu; alerjik kontakt dermatit potansiyeli.",        "EWG: 2"),
    "potassium sorbate":              ("Potasyum Sorbat",            "dikkatli kullan", "Dogal koruyucu; genellikle iyi tolere edilir.",                "EWG: 1-2"),
    "chlorphenesin":                  ("Klorfenesin",                "dikkatli kullan", "Koruyucu madde; bazi hassas kisilerde reaksiyon.",             "EWG: 4"),
    "ethylhexylglycerin":             ("Etilheksil Gliserin",        "dikkatli kullan", "Koruyucu destekleyici; deri hassasiyetine neden olabilir.",    "EWG: 2"),
    "sodium dehydroacetate":          ("Sodyum Dehidroasetat",       "dikkatli kullan", "Koruyucu madde; hassas dokularda tahris yapabilir.",           "EWG: 3"),
    "dehydroacetic acid":             ("Dehidroasetik Asit",         "dikkatli kullan", "Koruyucu madde; hassas ciltte reaksiyon.",                     "EWG: 3"),
    "piroctone olamine":              ("Pirokton Olamin",            "dikkatli kullan", "Anti-kepek aktif madde; uzun süre kullanımda tolere edilir.", "EWG: 3"),
    "chlorhexidine":                  ("Klorhekzidin",               "dikkatli kullan", "Antiseptik; mukoza ile temas halinde dikkat gerektirir.",      "EWG: 4"),
    "benzalkonium chloride":          ("Benzalkonyum Klorür",        "dikkatli kullan", "Koruyucu ve antiseptik; tahris potansiyeli yüksektir.",        "EWG: 5"),

    # ── Yüzey Aktif Maddeler (Dikkatli) ──
    "sodium lauroyl sarcosinate":     ("Sodyum Lauroil Sarkosinat",  "dikkatli kullan", "Sarkosin türevli; SLS'den nazik fakat alerjenik olabilir.",    "EWG: 3"),
    "sodium lauryl sulfoacetate":     ("Sodyum Lauril Sulfoasetat",  "dikkatli kullan", "SLS benzeri; SLS'den daha nazik fakat tahris olabilir.",       "EWG: 2"),
    "cocamide mea":                   ("Kokamid MEA",                "dikkatli kullan", "Köpük arttirici; nitrosamin oluşturma potansiyeli.",            "EWG: 3"),
    "sodium cocoamphoacetate":        ("Sodyum Kokamfooasetat",      "dikkatli kullan", "Ampoterik temizleyici; hassasiyet bildirilmistir.",             "EWG: 2"),
    "peg-40 hydrogenated castor oil": ("PEG-40 Hindistancevizi Yagi","dikkatli kullan", "PEG bilesiligi; safsizlik (1,4-dioksan) endisesi.",            "EWG: 3"),
    "ceteareth-20":                   ("Seteareth-20",               "dikkatli kullan", "PEG bazli emülgatör; safsizlik endisesi.",                     "EWG: 3"),
    "steareth-20":                    ("Steareth-20",                "dikkatli kullan", "PEG bazli emülgatör.",                                         "EWG: 3"),
    "steareth-2":                     ("Steareth-2",                 "dikkatli kullan", "PEG bazli emülgatör.",                                         "EWG: 2"),

    # ── Saç Kondisyonerleri (Dikkatli) ──
    "behentrimonium chloride":        ("Behentrimoniyum Klorür",     "dikkatli kullan", "Katyonik kondisyoner; deri ile temastan kaçinilmali.",          "EWG: 3"),
    "cetrimonium chloride":           ("Setrimoniyum Klorür",        "dikkatli kullan", "Katyonik kondisyoner; tahris edici olabilir.",                  "EWG: 3"),
    "guar hydroxypropyltrimonium chloride": ("Guar Hidroksipropiltrimoniyum Klorür", "dikkatli kullan", "Sac kondisyoner; katyonik yapida.", "EWG: 3"),
    "polyquaternium-7":               ("Polikateryum-7",             "dikkatli kullan", "Katyonik film olusturucu; olası birikim endisesi.",             "EWG: 3"),
    "polyquaternium-10":              ("Polikateryum-10",            "dikkatli kullan", "Selüloz bazli saç kondisyoner.",                                "EWG: 3"),
    "polyquaternium-37":              ("Polikateryum-37",            "dikkatli kullan", "Film olusturucu koyulastirici.",                                "EWG: 2"),
    "stearamidopropyl dimethylamine": ("Stearamidopropil Dimetilamin","dikkatli kullan","Saç kondisyoner bileşeni; bazik pH'da aktif.",                 "EWG: 3"),
    "amodimethicone":                 ("Amodimetikon",               "dikkatli kullan", "Reaktif silikon; saçta birikim yapabilir.",                    "EWG: 3"),
    "cetyl dimethicone":              ("Setil Dimetikon",            "dikkatli kullan", "Silikon emollient; hafif goz yeme potansiyeli.",               "EWG: 3"),
    "phenyl trimethicone":            ("Fenil Trimetikon",           "dikkatli kullan", "Saç için silikon; siklik silikona kiyasla daha güvenli.",      "EWG: 2"),

    # ── Kimyasal Güneş Filtreleri (Dikkatli) ──
    "octyl salicylate":               ("Oktil Salisilit (Oktisalat)","dikkatli kullan", "Kimyasal UV-B filtresi; salisilit türevi.",                    "EWG: 3"),
    "phenylbenzimidazole sulfonic acid": ("PBSA (Ensulizol)",        "dikkatli kullan", "UV-B filtresi; suda cozunur kimyasal filtre.",                 "EWG: 3"),
    "methylene bis-benzotriazolyl tetramethylbutylphenol": ("Tinosorb M", "dikkatli kullan", "Genis spektrum filtre; AB onaylı.",              "EWG: 2"),
    "bis-ethylhexyloxyphenol methoxyphenyl triazine": ("Tinosorb S", "dikkatli kullan", "Genis spektrum filtre; AB onaylı.",                           "EWG: 2"),
    "drometrizole trisiloxane":       ("Drometrizol Trisiloksan",    "dikkatli kullan", "Silikon bazli UV filtresi; AB onaylı.",                        "EWG: 3"),
    "diethylamino hydroxybenzoyl hexyl benzoate": ("DHHB/Uvinul A+","dikkatli kullan", "UVA filtresi; AB onaylı.",                                    "EWG: 2"),

    # ── Mineral ve İnorganikler (Dikkatli) ──
    "talc":                           ("Talk",                       "dikkatli kullan", "Mineral absorban; kontaminasyon (asbestiform lifler) endisesi.", "EWG: 3"),
    "ci 77742":                       ("Manganez Violesi (CI 77742)","dikkatli kullan", "Sentetik mineral pigment; mangan birikimi endisesi.",          "EC 1223/2009 Annex IV"),
    "ci 77288":                       ("Krom Oksit Yesil (CI 77288)","dikkatli kullan", "Sentetik mineral pigment; krom allerjisi potansiyeli.",        "EC 1223/2009 Annex IV"),
    "ci 42090":                       ("FD&C Mavi 1 (CI 42090)",     "dikkatli kullan", "Sentetik boya; bazi çalısmalarda alerjenik bulunmusstur.",     "EC 1223/2009 Annex IV"),
    "ci 15985":                       ("FD&C Sari 6 (CI 15985)",     "dikkatli kullan", "Sentetik azo boya; bazi kisilar icin alerjen.",                "EC 1223/2009 Annex IV"),

    # ── Retinoid ve Güçlü Aktifler (Dikkatli) ──
    "retinaldehyde":                  ("Retinaldehit (Retinal)",     "dikkatli kullan", "Retinolden daha güçlü; gebelikte kullanilmamali.",             "EC 1223/2009 Annex V"),
    "adapalene":                      ("Adapalen",                   "dikkatli kullan", "Sentetik retinoit; gebelikte kesinlikle kullanilmamali.",       "Recete gerektiren aktif"),
    "benzoic acid":                   ("Benzoik Asit",               "dikkatli kullan", "Dogal koruyucu; yüksek miktarda tahris edebilir.",             "EWG: 2-3"),

    # ══ RİSKLİ ══
    "methylparaben":                  ("Metilparaben",               "riskli",          "Ostrojenik aktivite potansiyeli, tumor dokusunda tespit edilmis.","EC 1223/2009 – maks %0.4"),
    "ethylparaben":                   ("Etilparaben",                "riskli",          "Paraben sinifi; hormonal aktivite susphesl.",                  "EC 1223/2009 – maks %0.4"),
    "propylparaben":                  ("Propilparaben",              "riskli",          "AB'de <3 yas urunlerinde yasak; hormon bozucu.",              "EC 1223/2009 Annex V – kisitli"),
    "butylparaben":                   ("Butilparaben",               "riskli",          "En guclu ostrojenik aktiviteye sahip paraben.",               "EC 1223/2009 Annex V – kisitli"),
    "isobutylparaben":                ("Izobutil Paraben",           "riskli",          "AB direktifi kapsaminda kisitli paraben.",                     "EC 1223/2009 Annex V – kisitli"),
    "isopropylparaben":               ("Izopropil Paraben",          "riskli",          "AB direktifi kapsaminda kisitli paraben.",                     "EC 1223/2009 Annex V – kisitli"),
    "sodium methylparaben":           ("Sodyum Metilparaben",        "riskli",          "Paraben tuzu; ayni endiseler gecerlidir.",                    "EC 1223/2009"),
    "formaldehyde":                   ("Formaldehit",                "riskli",          "Bilinen insan karsinojeni (IARC Grup 1); guclu alerjen.",     "EC 1223/2009 Annex V – maks %0.1"),
    "dmdm hydantoin":                 ("DMDM Hidantoin",             "riskli",          "Formaldehit salan koruyucu; kanserojenik bilesik salinimi.",  "EWG: 7"),
    "diazolidinyl urea":              ("Diazolidinilure",            "riskli",          "Formaldehit salan koruyucu.",                                  "EWG: 7"),
    "imidazolidinyl urea":            ("Imidazolidinilure",          "riskli",          "Formaldehit salan koruyucu.",                                  "EWG: 6"),
    "quaternium-15":                  ("Kuaternyum-15",              "riskli",          "En fazla formaldehit salan koruyucu; guclu alerjen.",         "EWG: 8"),
    "bronopol":                       ("Bronopol",                   "riskli",          "Formaldehit salabilir; nitrosamin olusturma riski.",           "EWG: 7"),
    "triclosan":                      ("Triklosan",                  "riskli",          "Antibakteriyal; hormon bozucu, AB'de kozmetikte yasakli.",    "EC 1223/2009 Annex II – yasakli"),
    "triclocarban":                   ("Triklokarban",               "riskli",          "Antibakteriyal; hormon bozucu endisesi.",                      "EWG: 7"),
    "dibutyl phthalate":              ("Dibutil Ftalat (DBP)",       "riskli",          "AB'de kozmetikte yasakli; hormonal bozucu, ureme toksik.",   "EC 1223/2009 Annex II – yasakli"),
    "diethyl phthalate":              ("Dietil Ftalat (DEP)",        "riskli",          "Hormonal aktivite susphesl; ureme sagligi endisesi.",          "EWG: 8"),
    "dimethyl phthalate":             ("Dimetil Ftalat (DMP)",       "riskli",          "Hormonal bozucu potansiyeli.",                                  "EWG: 8"),
    "p-phenylenediamine":             ("Para-Fenilendiamin (PPD)",   "riskli",          "Sac boyasi bileseni; guclu alerjen, kanserojen susphesl.",    "EC 1223/2009 Annex III – kisitli"),
    "resorcinol":                     ("Resorsinol",                 "riskli",          "Sac boyasinda kullanilir; tiroid bozucu, alerjen.",            "EC 1223/2009 Annex III – kisitli"),
    "toluene":                        ("Toluen",                     "riskli",          "Norotoksin; oje ve sac boyasinda bulunabilir.",                "EC 1223/2009 Annex II – kisitli"),
    "diethanolamine":                 ("Dietanolamin (DEA)",         "riskli",          "Nitrosamin olusturabilir; AB'de kozmetikte yasakli.",         "EC 1223/2009 Annex II – yasakli"),
    "coal tar":                       ("Komur Katrani",              "riskli",          "Kanserojen bilesenleri icerebilir.",                           "EWG: 10"),
    "lead acetate":                   ("Kursun Asetat",              "riskli",          "Norotoksin; AB ve FDA tarafindan kozmetikte yasakli.",        "EC 1223/2009 Annex II – yasakli"),
    "mercury":                        ("Civa",                       "riskli",          "Agir metal; norotoksin, AB'de yasakli.",                      "EC 1223/2009 Annex II – yasakli"),
    "thimerosal":                     ("Timerosal",                  "riskli",          "Civa bilesigi; AB kozmetik direktifinde yasakli.",             "EC 1223/2009 Annex II – yasakli"),

    # ── Ek Riskli Maddeler ──
    "methylchloroisothiazolinone":    ("Metilkloroizothiazolinon (MCI)", "riskli",      "AB'de leave-on ürünlerde yasakli; guclu alerjen.",            "EC 1223/2009 Annex V – kisitli"),
    "methylisothiazolinone":          ("Metilizothiazolinon (MI)",   "riskli",          "AB'de tum kozmetiklerde kisitli; alerjik kontakt dermatit.",  "EC 1223/2009 Annex V – kisitli"),
    "cocamide dea":                   ("Kokamid DEA",                "riskli",          "DEA türevidir; olasi nitrosamin olusumu; AB'de kisitli.",     "EC 1223/2009 Annex II – kisitli"),
    "lauramide dea":                  ("Lauramid DEA",               "riskli",          "DEA türevidir; nitrosamin olusturabilir.",                     "EC 1223/2009 kisitli"),
    "triethanolamine":                ("Trietanolamin (TEA)",         "riskli",          "Nitrosamin olusturabilir; hormonal aktivite susphesl.",        "EWG: 5-7"),
    "monoethanolamine":               ("Monoetanolamin (MEA)",        "riskli",          "Nitrosamin olusturma potansiyeli; tahris edici.",              "EWG: 5"),
    "boric acid":                     ("Borik Asit",                  "riskli",          "AB'de <3 yas urunlerinde yasakli; sistem toksisitesi.",       "EC 1223/2009 Annex III – kisitli"),
    "sodium borate":                  ("Sodyum Borat (Boraks)",       "riskli",          "Borik asit tuzu; AB'de kozmetiklerde kisitli.",               "EC 1223/2009 Annex III – kisitli"),
    "potassium bromate":              ("Potasyum Bromat",             "riskli",          "Oksidatif kanserojen; AB'de yasakli.",                         "EC 1223/2009 Annex II – yasakli"),
    "styrene":                        ("Stiren",                      "riskli",          "Olasi kanserojen (IARC 2A); plastik kaynakli.",               "EWG: 10"),
    "acrylamide":                     ("Akrilamid",                   "riskli",          "Kanserojen (IARC 2A); bazı ürünlerde safsizlik olarak bulunabilir.", "EWG: 10"),
    "1,4-dioxane":                    ("1,4-Dioksan",                 "riskli",          "Kanserojen safsizlik; SLES/PEG sentezinde yan ürün.",         "EWG: 8 – IARC 2B"),
    "paraphenylenediamine":           ("Para-Fenilendiamin",          "riskli",          "Sac boyasinda kullanilan guclu alerjen ve kanserojen susphesl.", "EC 1223/2009 Annex III – kisitli"),
    "ammonia":                        ("Amonyak",                     "riskli",          "Sac boyasinda pH yükseltici; solunum yolu tahris edici.",     "EC 1223/2009 Annex III – maks %6"),
    "hydrogen peroxide":              ("Hidrojen Peroksit",           "riskli",          "Guclu oksidan; doku hasari yapabilir; agartıcilarda kullanilir.", "EC 1223/2009 Annex III – kisitli"),
    "selenium sulfide":               ("Selenyum Sulfid",             "riskli",          "Anti-kepek aktif; selenyum birikim riski.",                    "EC 1223/2009 Annex III – kisitli"),
    "nickel sulfate":                 ("Nikel Sulfat",                "riskli",          "En yaygin temas alerjeni; AB'de kisitli.",                    "EC 1223/2009 Annex II – kisitli"),
    "cadmium":                        ("Kadmiyum",                    "riskli",          "Agir metal; birikimli toksik, kanserojen.",                    "EC 1223/2009 Annex II – yasakli"),
    "arsenic":                        ("Arsenik",                     "riskli",          "Agir metal kanserojen; AB'de yasakli.",                       "EC 1223/2009 Annex II – yasakli"),
    "chromium vi":                    ("Krom VI",                     "riskli",          "Alerjik kontakt dermatit; alti degerlikli form kanserojendir.","EWG: 9"),
    "silver nanoparticles":           ("Gumus Nanoparçacık",          "riskli",          "Nanoparçacik formunda deri birikimi ve argiria riski.",        "EWG: 8"),
    "nitrosodiethanolamine":          ("Nitrozodietanolamin (NDELA)", "riskli",          "Kanserojen nitrosamin; DEA/TEA reaksiyonuyla olusur.",        "EWG: 10 – IARC 2B"),
}

# ─────────────────────────────────────────────────────────────────────────────
# Ürün tipi tespiti
# ─────────────────────────────────────────────────────────────────────────────

_PRODUCT_TYPES = [
    (["shampoo", "sampuan", "şampuan"],                   "Şampuan"),
    (["conditioner", "sac kremi", "saç kremi"],           "Saç Kremi / Krem Balsam"),
    (["sunscreen", "spf", "sun cream", "gunes kremi"],    "Güneş Kremi"),
    (["foundation", "fondoten", "fondöten"],              "Fondöten"),
    (["mascara"],                                         "Maskara"),
    (["lipstick", "lip gloss", "dudak", "ruj"],           "Dudak Ürünü"),
    (["eye", "goz", "göz", "liner", "shadow"],            "Göz Makyajı"),
    (["serum"],                                           "Serum"),
    (["toner"],                                           "Tonik / Toner"),
    (["mask", "maske"],                                   "Maske"),
    (["body lotion", "vucut losyonu", "vücut losyonu"],   "Vücut Losyonu"),
    (["lotion", "losyon"],                                "Losyon"),
    (["cream", "krem", "moisturizer", "nemlendirici"],    "Nemlendirici Krem"),
    (["gel"],                                             "Jel"),
    (["deodorant", "antiperspirant"],                     "Deodorant"),
    (["cleanser", "temizleyici", "foam", "kopuk"],        "Temizleyici"),
    (["perfume", "cologne", "kolonya"],                   "Parfüm / Kolonya"),
    (["nail", "tirnak", "tırnak"],                        "Tırnak Ürünü"),
]


def _detect_product_type(text: str) -> str:
    low = text.lower()
    for keywords, label in _PRODUCT_TYPES:
        if any(k in low for k in keywords):
            return label
    return "Kozmetik Ürün"


# ─────────────────────────────────────────────────────────────────────────────
# OCR metninden içerik listesi çıkarma
# ─────────────────────────────────────────────────────────────────────────────

_INGREDIENT_HEADERS = re.compile(
    r'(?i)(ingredients?|i[nñ]gredients?|i[çc]indekiler|inci|composition|contains?|bilesim|bileşim)\s*[:\-]?\s*',
)


def _extract_ingredient_text(ocr_text: str) -> str:
    """İçerik bölümünü bulur; bulamazsa tüm metni döner."""
    m = _INGREDIENT_HEADERS.search(ocr_text)
    if m:
        return ocr_text[m.end():]
    return ocr_text


def _parse_ingredient_names(raw: str) -> list:
    """Virgülle ayrılmış ingredient listesini temizlenmiş liste olarak döner."""
    # Parantez içindeki virgülleri geçici olarak değiştir
    raw = re.sub(r'\(([^)]*)\)', lambda m: '(' + m.group(1).replace(',', ';') + ')', raw)
    # Satır sonu + virgül kombinasyonlarını düzelt
    raw = raw.replace('\n', ', ')

    items = re.split(r',', raw)
    result = []
    for item in items:
        item = re.sub(r'\(.*?\)', '', item)          # parantez içini kaldır
        item = re.sub(r'[*†‡§¶\[\]0-9]', '', item)  # özel karakterler ve rakamlar
        item = re.sub(r'\s+', ' ', item).strip(' .,;:-')
        if 2 <= len(item) <= 80:
            result.append(item)
    return result


# ─────────────────────────────────────────────────────────────────────────────
# Tek ingredient eşleştirme
# ─────────────────────────────────────────────────────────────────────────────

def _lookup(name: str):
    """(turkish, risk_level, reason, regulation) döner veya None."""
    key = name.lower().strip()

    # 1. Tam eşleşme
    if key in _DB:
        return _DB[key]

    # 2. Her iki yöne kısmi eşleşme (DB key içinde mi, ya da tersi)
    for db_key, val in _DB.items():
        if db_key in key or key in db_key:
            if abs(len(db_key) - len(key)) <= 6:
                return val

    # 3. Pattern kuralları
    if re.search(r'\bparaben\b', key):
        return ("Paraben Bileşiği", "riskli",
                "Paraben sınıfı; hormonal aktivite şüphesi.",
                "EC 1223/2009 Annex V")

    if re.search(r'phthalate|ftalat', key):
        return ("Ftalat Bileşiği", "riskli",
                "Hormonal bozucu potansiyeli.",
                "EC 1223/2009 kısıtlı")

    if re.search(r'formaldehyde|formaldehit', key):
        return ("Formaldehit/Serbest Bırakıcı", "riskli",
                "Bilinen kanserojen.",
                "EC 1223/2009 Annex V")

    if re.match(r'^peg-\d+|^polyethylene glycol', key):
        return ("PEG Bileşiği", "dikkatli kullan",
                "PEG bileşiği; safsızlık içerebilir, deri geçirgenliğini artırabilir.",
                "EWG: 3-4")

    if re.match(r'^ci\s*\d+', key):
        return ("Sentetik Boya (CI)", "dikkatli kullan",
                "Sentetik renk maddesi; hassas kişilerde reaksiyon gösterebilir.",
                "EC 1223/2009 Annex IV")

    if key.startswith('ceramide'):
        return ("Seramid", "güvenli",
                "Cilt bariyerini onarır, lipid yapısını destekler.",
                "EWG: 1")

    if re.search(r'tocopherol|tokoferol', key):
        return ("E Vitamini Türevi", "güvenli",
                "E vitamini türevi; antioksidan.",
                "EWG: 1-2")

    if re.search(r'amino acid|amino asit', key):
        return ("Amino Asit", "güvenli",
                "Protein yapı taşı; güvenli.",
                "EWG: 1")

    if re.search(r'siloxane|silicone', key):
        return ("Silikon Bileşiği", "dikkatli kullan",
                "Silikon; biyobirikimli olabilir.",
                "EWG: 3-4")

    if re.search(r'\bextract\b', key) and 'coal' not in key:
        return ("Bitki Ekstresi", "güvenli",
                "Bitkisel ekstrakt; genel olarak güvenli.",
                "EWG: 1-2")

    if re.search(r'\boil\b', key) and 'mineral oil' not in key:
        return ("Bitkisel Yağ", "güvenli",
                "Bitkisel yağ; emollient, genel olarak güvenli.",
                "EWG: 1-2")

    if 'butter' in key:
        return ("Bitkisel Yağ/Tereyağı", "güvenli",
                "Bitkisel emollient.",
                "EWG: 1")

    # ── ML modeli ile tahmin (son çare) ──────────────────────────────────────
    if _ML_MODEL is not None:
        try:
            import numpy as np
            proba     = _ML_MODEL.predict_proba([name])[0]
            max_proba = float(np.max(proba))
            predicted = _ML_MODEL.classes_[int(np.argmax(proba))]

            if max_proba >= 0.70:
                return (
                    "",
                    predicted,
                    f"ML modeli tahmini (güven: {max_proba:.0%}); veritabanında kayıt yok.",
                    "TF-IDF + Random Forest",
                )
            else:
                return (
                    "",
                    "dikkatli kullan",
                    f"ML tahmini belirsiz (güven: {max_proba:.0%}); bağımsız doğrulama önerilir.",
                    "TF-IDF + Random Forest – düşük güven",
                )
        except Exception:
            pass

    return None  # Bilinmiyor


# ─────────────────────────────────────────────────────────────────────────────
# Güvenlik puanı hesaplama
# ─────────────────────────────────────────────────────────────────────────────

_PRODUCT_BASE_SCORES = {
    "Serum":                   90,
    "Nemlendirici Krem":       90,
    "Maske":                   89,
    "Tonik / Toner":           89,
    "Vücut Losyonu":           89,
    "Losyon":                  89,
    "Jel":                     88,
    "Göz Makyajı":             88,
    "Maskara":                 87,
    "Güneş Kremi":             87,
    "Temizleyici":             87,
    "Şampuan":                 86,
    "Saç Kremi / Krem Balsam": 86,
    "Fondöten":                85,
    "Deodorant":               85,
    "Tırnak Ürünü":            83,
    "Dudak Ürünü":             83,
    "Parfüm / Kolonya":        80,
    "Kozmetik Ürün":           88,
}


def _position_weight(pos: int) -> float:
    """Listedeki sıra → konsantrasyon ağırlığı. İlk maddeler daha fazla etkiler."""
    if pos <= 2:  return 2.0
    if pos <= 5:  return 1.5
    if pos <= 9:  return 1.2
    if pos <= 14: return 1.0
    return 0.7


def _calculate_score(ingredients_result: list, product_type: str = "Kozmetik Ürün") -> int:
    """
    Çok faktörlü puanlama (40–95 arası):
      - Ürün tipine göre taban puan
      - Riskli / dikkatli maddelere pozisyon ağırlıklı ceza
      - Riskli / dikkatli oran cezası
      - Toplam içerik sayısı düzeltmesi
    """
    base  = _PRODUCT_BASE_SCORES.get(product_type, 88)
    total = len(ingredients_result)

    if total == 0:
        return base

    riskli_penalty   = 0.0
    dikkatli_penalty = 0.0
    riskli_count     = 0
    dikkatli_count   = 0

    for pos, ing in enumerate(ingredients_result):
        w     = _position_weight(pos)
        level = ing['risk_level']
        if level == 'riskli':
            riskli_penalty += 25 * w
            riskli_count   += 1
        elif level == 'dikkatli kullan':
            dikkatli_penalty += 1.8 * w
            dikkatli_count   += 1

    riskli_penalty   = min(riskli_penalty,   58.0)
    dikkatli_penalty = min(dikkatli_penalty, 58.0)

    ratio_penalty  = 0
    riskli_ratio   = riskli_count   / total
    dikkatli_ratio = dikkatli_count / total

    if riskli_ratio > 0.25:
        ratio_penalty += 8
    elif riskli_ratio > 0.15:
        ratio_penalty += 5

    if dikkatli_ratio > 0.50:
        ratio_penalty += 5
    elif dikkatli_ratio > 0.35:
        ratio_penalty += 3

    count_adj = 0
    if total < 5:
        count_adj = -2
    elif total >= 25:
        count_adj = 2
    elif total >= 15:
        count_adj = 1

    score = base - riskli_penalty - dikkatli_penalty - ratio_penalty + count_adj
    return int(max(35, min(95, round(score))))


# ─────────────────────────────────────────────────────────────────────────────
# Özet ve öneri oluşturma
# ─────────────────────────────────────────────────────────────────────────────

def _build_summary(ingredients_result: list, score: int) -> tuple:
    total      = len(ingredients_result)
    guvenli    = sum(1 for i in ingredients_result if i['risk_level'] == 'güvenli')
    dikkatli   = sum(1 for i in ingredients_result if i['risk_level'] == 'dikkatli kullan')
    riskli_lst = [i for i in ingredients_result if i['risk_level'] == 'riskli']

    if total == 0:
        return (
            "OCR metni yeterli içerik bilgisi içermiyor.",
            "Lütfen içeriklerin yazılı olduğu etiketi daha net fotoğraflayın."
        )

    if score >= 80:
        summary = (
            f"Ürün {total} içerik maddesi içermektedir; {guvenli} tanesi güvenli, "
            f"{dikkatli} tanesi dikkat gerektiren kategorisindedir."
        )
        rec = "Ürün genel olarak güvenli görünmektedir. Kişisel hassasiyetlerinizi göz önünde bulundurun."

    elif score >= 60:
        riskli_kisim = f" ve {len(riskli_lst)} riskli madde" if riskli_lst else ""
        summary = (
            f"Ürün {total} içerik maddesi içermektedir. {dikkatli} dikkat gerektiren madde"
            f"{riskli_kisim} tespit edilmiştir."
        )
        rec = "Hassas cilt sahipleri için patch testi önerilir. Uzun süreli kullanımda dikkatli olun."

    elif score >= 40:
        isimler = ", ".join(i['name'] for i in riskli_lst[:3])
        summary = (
            f"Ürün {len(riskli_lst)} riskli madde içermektedir ({isimler}). "
            f"Ayrıca {dikkatli} dikkat gerektiren madde mevcuttur."
        )
        rec = "Bu ürünün uzun süreli kullanımından kaçının. Daha güvenli alternatifler değerlendirilebilir."

    else:
        isimler = ", ".join(i['name'] for i in riskli_lst[:4])
        summary = (
            f"Ürün çok sayıda riskli madde içermektedir: {isimler}. "
            f"EC 1223/2009 ve EWG kriterleri açısından ciddi endişeler mevcuttur."
        )
        rec = "Bu ürünü kullanmaktan kaçınmanızı öneririz. Özellikle hassas ciltler ve hamile bireyler için uygun değildir."

    return summary, rec


# ─────────────────────────────────────────────────────────────────────────────
# Ana fonksiyon (app.py'nin çağırdığı)
# ─────────────────────────────────────────────────────────────────────────────

def analyze_ingredients(ocr_text: str) -> dict:
    if not ocr_text or len(ocr_text.strip()) < 5:
        return {
            "ingredients": [],
            "safety_score": 0,
            "summary": "OCR metni boş veya okunamadı.",
            "recommendation": "Lütfen daha net bir fotoğraf çekin.",
            "product_type": "Bilinmiyor",
        }

    product_type = _detect_product_type(ocr_text)

    ingredient_section = _extract_ingredient_text(ocr_text)
    names = _parse_ingredient_names(ingredient_section)

    ingredients_result = []
    for name in names:
        match = _lookup(name)
        if match:
            turkish, risk, reason, regulation = match
            ingredients_result.append({
                "name":         name,
                "turkish_name": turkish,
                "risk_level":   risk,
                "reason":       reason,
                "regulation":   regulation,
            })
        else:
            ingredients_result.append({
                "name":         name,
                "turkish_name": "",
                "risk_level":   "bilinmiyor",
                "reason":       "Veritabanında kayıt bulunamadı.",
                "regulation":   "—",
            })

    # "bilinmiyor"u görselde "dikkatli kullan" gibi göstermek için map
    for i in ingredients_result:
        if i['risk_level'] == 'bilinmiyor':
            i['risk_level'] = 'dikkatli kullan'
            i['reason']     = 'Veritabanında kayıt yok; bağımsız doğrulama önerilir.'

    score = _calculate_score(ingredients_result, product_type)
    summary, recommendation = _build_summary(ingredients_result, score)

    return {
        "ingredients":    ingredients_result,
        "safety_score":   score,
        "summary":        summary,
        "recommendation": recommendation,
        "product_type":   product_type,
    }
