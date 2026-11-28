"""
🤖 AGENT LİGİ — profil-tabanlı çoklu ajan motoru
================================================
Üç ajan, AYNI para (1.000 TL), AYNI dönem (1 ay), FARKLI karakter:

  🛡 TEMKİNLİ — düşük risk. Sadece kanıtla pozitif/başabaş pazarlar,
                TEK öncelik, dar oran tavanı, erken PAS.
  📋 MEMUR    — orta risk. Aynı kanıt seti + biraz gevşek eşikler,
                ALT 2.5'e izin, orta oran tavanı.
  🎯 AVCI     — risk sever ama KAZANMA odaklı. SHARP (oran hareketi)
                önceliği, yüksek oran bandı (1.30+), geniş kombine tavanı.
                KG_VAR yine yasak (kanıt: -%22.5 — risk almak ayrı,
                bilerek kaybetmek ayrı).

Ortak kanıt tabanı (227 karar bahis, 2026-07):
  KG_YOK %80/+1.3 · UST_25 %77/+0.4 · GUCLU_FAV %79/-1.8 · KG_VAR %60/-22.5
  1-2 ayak 10/10 kazanç vs 3 ayak %41/-27.2

Worker: agents.run_all() — her profil kendi kasasında kupon kurar.
Settle/recompute: auto_settle zaten TÜM portföyleri dolaşıyor.
"""
from __future__ import annotations

import sys
import time
from datetime import datetime, timezone
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(THIS_DIR))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import db
from paper_engine import PaperEngine

INITIAL = 1000.0
SECENEK_SIRA = {"1": 0, "0": 1, "2": 2}

TARGET_PCT = 1.50            # hepsi için 1.000 → 2.500 (adil kıyas)

PROFILES: dict[str, dict] = {
    "TEMKINLI_V1": {
        # 🔄 ERA-4 (24.10.2026) — GERİ ÇAĞRILDI. Emeklilik kararı ERA-3
        # tasfiyesinde verilmişti ama o karar BOZUK SAYILARA dayanıyordu:
        # lig P&L'i kasa alanlarından hesaplanıyordu ve kadro dışı bırakma
        # işlemi o alanları değiştirdiği için yüzdeler anlamsızdı (EUVOX
        # +232 TL kârdayken -%100 görünüyordu). Ciro bazlı ölçümde bu
        # ajanların bir kısmı ARTIDA çıktı — TERS +%14,1 · ERKENKUŞ +%10,0.
        # Hipotez ve filtreler aynen korundu; yalnız karne sıfırlandı.
        "name": "TEMKİNLİ (düşük risk)",
        "model": "MOTOR-V1",
        "stop_pct": -0.15,
        "markets": {"KG_YOK", "UST_25", "ALT_25"},
        "fav_min": 0.68,
        "min_mp": 0.63, "min_odds": 1.18,
        "combo_cap": 2.60, "max_daily": 2, "max_open": 4,
        "max_tek": 1, "loss_streak": 3,
        "tek_stake": 0.05, "k3_stake": 0.04,
        "sort": "safety",                   # model_prob desc
    },
    "MEMUR_V1": {
        # 🔄 ERA-4 (24.10.2026) — GERİ ÇAĞRILDI. Emeklilik kararı ERA-3
        # tasfiyesinde verilmişti ama o karar BOZUK SAYILARA dayanıyordu:
        # lig P&L'i kasa alanlarından hesaplanıyordu ve kadro dışı bırakma
        # işlemi o alanları değiştirdiği için yüzdeler anlamsızdı (EUVOX
        # +232 TL kârdayken -%100 görünüyordu). Ciro bazlı ölçümde bu
        # ajanların bir kısmı ARTIDA çıktı — TERS +%14,1 · ERKENKUŞ +%10,0.
        # Hipotez ve filtreler aynen korundu; yalnız karne sıfırlandı.
        "name": "MEMUR (orta risk)",
        "model": "MOTOR-V1",
        "stop_pct": -0.20,
        "markets": {"KG_YOK", "UST_25", "ALT_25"},
        "fav_min": 0.66,
        "min_mp": 0.62, "min_odds": 1.22,
        "combo_cap": 3.20, "max_daily": 2, "max_open": 5,
        "max_tek": 1, "loss_streak": 4,
        "tek_stake": 0.05, "k3_stake": 0.04,
        "sort": "score",                    # signal_score desc
    },
    "AVCI_V1": {
        "name": "AVCI (risk sever, kazanma odaklı)",
        "model": "MOTOR-V1",
        "stop_pct": -0.25,
        "markets": {"KG_YOK", "UST_25", "ALT_25"},
        "fav_min": 0.58,
        "min_mp": 0.55, "min_odds": 1.30,   # yüksek oran bandı (1.35-1.55 en az kötüydü)
        # 📈 HACİM (19.09, kullanıcı: "Mavi başarılı, oynasınlar, 10'a kadar
        # yolu var — kanıt için n lazım"): günde 10 · açık 10 (100 ₺ sabit
        # bahiste 1.000 ₺ kasayı aşmayan tavan). Tek/kombine oranı korundu:
        # eski 2/3 → 7/10. (Önceki: günde 3 · açık 6 · tek 2.)
        "combo_cap": 4.50, "max_daily": 10, "max_open": 10,
        "max_tek": 7, "loss_streak": 5,
        "tek_stake": 0.06, "k3_stake": 0.05,
        "sort": "hunt",                     # SHARP > edge > oran
    },
    # ── MODEL-AJANLARI: bağımsız Poisson gol modeli (independent_model) ──
    "HOCA_V1": {
        # 🔄 ERA-4 (24.10.2026) — GERİ ÇAĞRILDI. Emeklilik kararı ERA-3
        # tasfiyesinde verilmişti ama o karar BOZUK SAYILARA dayanıyordu:
        # lig P&L'i kasa alanlarından hesaplanıyordu ve kadro dışı bırakma
        # işlemi o alanları değiştirdiği için yüzdeler anlamsızdı (EUVOX
        # +232 TL kârdayken -%100 görünüyordu). Ciro bazlı ölçümde bu
        # ajanların bir kısmı ARTIDA çıktı — TERS +%14,1 · ERKENKUŞ +%10,0.
        # Hipotez ve filtreler aynen korundu; yalnız karne sıfırlandı.
        # ÇİFT-ONAY hipotezi: model + piyasa AYNI fikirdeyse oyna.
        # Backtest dersi: modelin doğru kullanımı teyit, tahmin değil.
        "name": "HOCA (Poisson çift-onay)",
        "model": "MOTOR-V1+RATING",
        "stop_pct": -0.15,
        "markets": {"KG_YOK", "UST_25", "ALT_25"},
        "fav_min": 0.58,
        "min_mp": 0.58, "min_odds": 1.20,
        "combo_cap": 2.80, "max_daily": 2, "max_open": 4,
        "max_tek": 1, "loss_streak": 3,
        "tek_stake": 0.05, "k3_stake": 0.04,
        "sort": "safety",
        "mode": "confirm", "confirm_max_dev": 0.10,
        "pas_tolerance_days": 10,
    },
    "SIMYACI_V1": {
        # 🔄 ERA-4 (24.10.2026) — GERİ ÇAĞRILDI. Emeklilik kararı ERA-3
        # tasfiyesinde verilmişti ama o karar BOZUK SAYILARA dayanıyordu:
        # lig P&L'i kasa alanlarından hesaplanıyordu ve kadro dışı bırakma
        # işlemi o alanları değiştirdiği için yüzdeler anlamsızdı (EUVOX
        # +232 TL kârdayken -%100 görünüyordu). Ciro bazlı ölçümde bu
        # ajanların bir kısmı ARTIDA çıktı — TERS +%14,1 · ERKENKUŞ +%10,0.
        # Hipotez ve filtreler aynen korundu; yalnız karne sıfırlandı.
        # DEĞER hipotezi (KONTROL DENEYİ): model piyasadan >= +6p yüksek
        # dediğinde oyna. Backtest -%8 dedi — canlı kontrol grubu; kazanırsa
        # hipotez ayağa kalkar, kaybederse kanıt pekişir. Küçük stake.
        "name": "SİMYACI (model-değer deneyi)",
        "model": "MOTOR-V1+RATING",
        "stop_pct": -0.25,
        "markets": {"KG_YOK", "UST_25", "ALT_25"},
        "fav_min": 0.50,
        "min_mp": 0.50, "min_odds": 1.30,
        "combo_cap": 4.00, "max_daily": 2, "max_open": 4,
        "max_tek": 2, "loss_streak": 4,
        "tek_stake": 0.04, "k3_stake": 0.03,
        "sort": "value",
        "mode": "value", "value_min_edge": 0.03,
        "pas_tolerance_days": 10,
    },
    "ERKENKUS_V1": {
        # 🔄 ERA-4 (24.10.2026) — GERİ ÇAĞRILDI. Emeklilik kararı ERA-3
        # tasfiyesinde verilmişti ama o karar BOZUK SAYILARA dayanıyordu:
        # lig P&L'i kasa alanlarından hesaplanıyordu ve kadro dışı bırakma
        # işlemi o alanları değiştirdiği için yüzdeler anlamsızdı (EUVOX
        # +232 TL kârdayken -%100 görünüyordu). Ciro bazlı ölçümde bu
        # ajanların bir kısmı ARTIDA çıktı — TERS +%14,1 · ERKENKUŞ +%10,0.
        # Hipotez ve filtreler aynen korundu; yalnız karne sıfırlandı.
        # ⏰ ERKENKUŞ: Era-1 arşiv madenciliğinin (315 bahis) tek pozitif cebi:
        # kickoff'a >48 saat kala girilen bahisler %80 isabet / +1.3% flatROI
        # (n=44); 6-18sa penceresi -%26 (ölüm penceresi). Mantık: erken pazar
        # gevşek — kitap bilgiyi sindirmemiş; CLV>0 yakalama şansı en yüksek
        # (CLV>0 bahisler %73/-7.6 vs CLV<=0 %66/-14.5). Avrupa saat bandı
        # filtresi de kanıttan (12-24 UTC: -9%; Asya sabahı: -20%).
        "name": "ERKENKUŞ (erken pazar avcısı)",
        "model": "MOTOR-V1",
        "stop_pct": -0.20,
        "markets": {"KG_YOK", "UST_25", "ALT_25"},
        "fav_min": 0.65,
        "min_mp": 0.62, "min_odds": 1.20,
        "combo_cap": 3.00, "max_daily": 2, "max_open": 5,
        "max_tek": 1, "loss_streak": 4,
        "tek_stake": 0.05, "k3_stake": 0.04,
        "sort": "safety",
        "min_lead_h": 40, "kick_hours": None,
        "pas_tolerance_days": 10,
    },
    "POPULER_V1": {
        # 🔥 POPÜLER: iddaa.com'un GERÇEK yazarları (contentv2 editors, track
        # record'lu) + KONSENSÜS (aynı pick'e ≥2 yazar = kalabalık bilgeliği
        # vekili) + SHARP teyidi (currentOdd < pick oranı = piyasa da o yöne).
        # Not: gerçek oynanma-%'si API'de yok; konsensüs+sharp en dürüst vekil.
        # Yazar seçimi hipotezi gereği KG dahil tüm desteklenen pazarlar açık.
        # 🗓 ERA-2 (23 Ağu 2026): sezon geldi → UYANDIRILDI. Off-season'daki
        # −%71 karnesi arşivde kaldı; yazar picks'i sezonda gerçek maçlara
        # dayanıyor, hipotez temiz sayfayla yeniden ölçülüyor.
        "name": "POPÜLER (yazar + konsensüs)",
        "retired": True,
        # 🏁 EMEKLİ (ERA-4): ciro bazlı ölçümde -%44,7 (n=48) — kontrol
        # çizgisinin (JOKER -%2,8) 42 puan altında. Diğer emeklilikler bozuk
        # sayılara dayandığı için geri alındı; bu karar ÖLÇÜLDÜ ve duruyor.
        "model": "YOK-TIPSTER",
        "stop_pct": -0.20,
        "markets": set(), "fav_min": 0.0,      # kendi aday kaynağı var
        "min_mp": 0.0, "min_odds": 1.25,
        "combo_cap": 3.50, "max_daily": 2, "max_open": 5,
        "max_tek": 2, "loss_streak": 4,
        "tek_stake": 0.05, "k3_stake": 0.04,
        "sort": "pop",
        "mode": "popular", "pop_min_score": 0.45,
    },
    "CESUR_V1": {
        # 🦁 CESUR: 30-gün piyasa taramasının (2.129 maç) ana bulgusu:
        # iddaa marjı ORTA-ORAN (1.60-2.00) favorilerde en ince: −%2.6
        # (sıfıra en yakın bölge, n=449). Tüm eski ajanlar en pahalı bölgede
        # (1.10-1.40: −14/−22) kümelenmişti. CESUR tek başına bu bölgeyi oynar.
        "name": "CESUR (orta-oran ÜST avcısı 1.60-2.00) v1.2",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: n=138 · getiri −%24,1 · JOKER'in (−%12,0) altında
        # ⚠️ Model beyanı DÜZELTİLDİ (v1.2): CESUR hiçbir model kullanmaz —
        # adayı vig'siz PİYASA olasılığından seçer (_midband_candidates).
        # Eski "MOTOR-V1" beyanı yanlıştı (davranışı etkilemiyordu).
        "model": "YOK-FIYAT-BANDI",
        # v1.1 (canlı veri, 2026-08-14): ALT bacağı atıldı (%38/−39.5 sızıntı);
        # UST %75/+21.9 · KG_YOK %71/+16 · TEK +27.4 vs K3 −5.5 → TEK ağırlık.
        # v1.2 (ajan_karne.py, 2026-09-17) — kullanıcı: "Cesur'da sorun var,
        # önceki haline bak, düzelt, kredi aç." 98 bahis üç dönemde incelendi:
        #   · TEKNİK HATA YOK: dönem 3'ün 17 bahsinin skoru iddaa'dan yeniden
        #     çekildi, 17'si de defterle uyuşuyor. Kod v1.1'den beri aynı.
        #   · KG_YOK BACAĞI ÇÖKTÜ: v1.1'den beri 8/21 (%38, fiyat %61), dönem
        #     3'te 0/6. ÜST üç dönemde 33/52 (%63,5, fiyat %61) ve CLV'si her
        #     dönem pozitif → v1.1'de ALT nasıl atıldıysa KG_YOK atıldı.
        #   · GEÇ GİRİŞ: maça <12 sa kala kurulan bahis ÜÇ dönemde de fiyatın
        #     altında (11/21). Dönem 3'te bahislerin %47'si bu bölgedeydi
        #     (önceki dönemlerde %14-19). 36 sa+ girişler dönem 1-2'de 17/22.
        #   · DÜRÜST NOT: 98 bahisin tamamında CESUR fiyatın ~6 puan altında;
        #     dönem 2'nin parlak sonucu büyük ölçüde şanstı. v1.2 kanıtlanmış
        #     bir üstünlüğü geri getirmez — kaçağı kapatır, yeni sınav açar.
        # ÖN KAYITLI KARAR (v1.2 penceresi, 40 bahiste — sonuç görülmeden):
        #   CLV ort. > 0 VE isabet ≥ fiyat           → sürer
        #   CLV ort. ≤ 0 VE isabet < fiyat − 5 puan  → emekli
        #   arası                                    → 80 bahise uzatılır
        "stop_pct": -0.25,
        "markets": {"UST_25"},
        "min_lead_h": 12,
        "fav_min": 0.50,
        "min_mp": 0.48, "min_odds": 1.60, "max_odds": 2.00,
        # 📈 HACİM (19.09): günde 10 · açık 10 · tek 10 (AVCI notuna bak).
        # (Önceki: günde 3 · açık 6 · tek 3.) v1.2 ön kaydı bahis SAYISINA
        # bağlı (40) — hacim kuralı değiştirmez, yalnız hükmü öne çeker.
        "combo_cap": 4.50, "max_daily": 10, "max_open": 10,
        "max_tek": 10, "loss_streak": 5,
        "tek_stake": 0.05, "k3_stake": 0.035,
        "sort": "score", "mode": "midband",
    },
    "TERS_V1": {
        # 🔄 ERA-4 (24.10.2026) — GERİ ÇAĞRILDI. Emeklilik kararı ERA-3
        # tasfiyesinde verilmişti ama o karar BOZUK SAYILARA dayanıyordu:
        # lig P&L'i kasa alanlarından hesaplanıyordu ve kadro dışı bırakma
        # işlemi o alanları değiştirdiği için yüzdeler anlamsızdı (EUVOX
        # +232 TL kârdayken -%100 görünüyordu). Ciro bazlı ölçümde bu
        # ajanların bir kısmı ARTIDA çıktı — TERS +%14,1 · ERKENKUŞ +%10,0.
        # Hipotez ve filtreler aynen korundu; yalnız karne sıfırlandı.
        # 🪞 TERS: yazar-tersleme hipotezi. Ampirik: yazar sinyallerinin
        # KARŞI tarafı %88 isabet / +73.8% ROI (n=16 — küçük örneklem!).
        # Kontrast: KURUCU'yu terslemek ÇALIŞMIYOR (−7.7%) → bu "her kötüyü
        # tersle" değil; yalnız marjdan-daha-kötü kaynak terslenir. Yazarlar
        # off-season'da −%76'ydı; sezonda değişebilir → küçük stake deneyi.
        # Yazar KG_VAR'ı terslerken KG_YOK oynanır vb. (hipotez bütünlüğü).
        "name": "TERS (yazar-tersleme deneyi)",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: n=26 · getiri −%24,3
        "model": "YOK-TIPSTER-TERS",
        "stop_pct": -0.25,
        "markets": set(), "fav_min": 0.0,
        "min_mp": 0.0, "min_odds": 1.30, "max_odds": 2.10,
        "combo_cap": 4.00, "max_daily": 2, "max_open": 5,
        "max_tek": 2, "loss_streak": 4,
        "tek_stake": 0.04, "k3_stake": 0.03,
        "sort": "score", "mode": "fade",
        "pas_tolerance_days": 10,
    },
    "KALECI_V1": {
        # 🔄 ERA-4 (24.10.2026) — GERİ ÇAĞRILDI. Emeklilik kararı ERA-3
        # tasfiyesinde verilmişti ama o karar BOZUK SAYILARA dayanıyordu:
        # lig P&L'i kasa alanlarından hesaplanıyordu ve kadro dışı bırakma
        # işlemi o alanları değiştirdiği için yüzdeler anlamsızdı (EUVOX
        # +232 TL kârdayken -%100 görünüyordu). Ciro bazlı ölçümde bu
        # ajanların bir kısmı ARTIDA çıktı — TERS +%14,1 · ERKENKUŞ +%10,0.
        # Hipotez ve filtreler aynen korundu; yalnız karne sıfırlandı.
        # 🧤 KALECİ: 546-bahis örüntü analizinin "kazanan kesişimi" — iki
        # dönemde de tekrarlayan ÜÇ örüntüyü tek gövdede birleştirir:
        #   1) KG_YOK tek pozitif pazar (+8.0%, %80 isabet; Era-1'de de +)
        #   2) 1.30-1.55 bandı = en dar fiyat uçurumu (−5p vs kısa oranda −17p)
        #   3) U-zamanlama: 6-40sa ÖLÜM PENCERESİ yasak (iki dönemde −26/−31);
        #      yalnız çok-erken (>40sa) veya geç (<6sa) girer.
        "name": "KALECİ (düşük-gol kesişim uzmanı)",
        "model": "MOTOR-V1",
        "stop_pct": -0.20,
        "markets": {"KG_YOK", "ALT_25"},
        "fav_min": 1.01,                    # 1X2 kapalı — saf düşük-gol ailesi
        "min_mp": 0.60, "min_odds": 1.30, "max_odds": 1.55,
        "combo_cap": 3.20, "max_daily": 2, "max_open": 5,
        "max_tek": 2, "loss_streak": 4,
        "tek_stake": 0.05, "k3_stake": 0.04,
        "sort": "safety",
        "lead_forbid": (6, 40),             # ölüm penceresi yasağı
        "pas_tolerance_days": 10,
    },
    "JOKER_V1": {
        # 🃏 JOKER: KONTROL AJANI — deterministik-rastgele seçim (şans çizgisi).
        # Bilimsel amaç: her ajanın geçmesi gereken taban; JOKER'i yenemeyen
        # "beceri" iddia edemez. Beklenen ROI ≈ −marj (dürüst referans).
        "name": "JOKER (rastgele kontrol)",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: kontrol çizgisi — kullanıcı: 'kafa karıştırıyor'
        "model": "YOK-RASTGELE",
        "stop_pct": -0.30,
        "markets": set(), "fav_min": 0.0,
        "min_mp": 0.0, "min_odds": 1.50, "max_odds": 2.20,
        # 📈 HACİM (19.09): kontrol çizgisi yarıştığı ajanlarla AYNI hacimde
        # oynamalı — günde 10 · açık 10 · tek 10. (Önceki: 2 · 5 · 2.)
        "combo_cap": 5.00, "max_daily": 10, "max_open": 10,
        "max_tek": 10, "loss_streak": 99,
        "tek_stake": 0.03, "k3_stake": 0.025,
        "sort": "score", "mode": "joker",
    },
    "KONSEY_V1": {
        # 🔄 ERA-4 (24.10.2026) — GERİ ÇAĞRILDI. Emeklilik kararı ERA-3
        # tasfiyesinde verilmişti ama o karar BOZUK SAYILARA dayanıyordu:
        # lig P&L'i kasa alanlarından hesaplanıyordu ve kadro dışı bırakma
        # işlemi o alanları değiştirdiği için yüzdeler anlamsızdı (EUVOX
        # +232 TL kârdayken -%100 görünüyordu). Ciro bazlı ölçümde bu
        # ajanların bir kısmı ARTIDA çıktı — TERS +%14,1 · ERKENKUŞ +%10,0.
        # Hipotez ve filtreler aynen korundu; yalnız karne sıfırlandı.
        # 🏛 KONSEY: iç-Polymarket — 8 seçmen ajanın filtrelerini aynı maça
        # uygular; SERVET-AĞIRLIKLI oy (kasa/1000, 0.25-2.0 aralığı) + quorum
        # (≥3 seçmen) + aile-çeşitliliği (≥2 kaynak: motor/model/band) sağlayan
        # pick'leri oynar. Fayda VARSAYILMAZ: ligde yarışır, skor ölçer.
        "name": "KONSEY (ajan heyeti — iç-Polymarket)",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: n=51 · getiri −%20,5 · JOKER'in altında
        "model": "YOK-HEYET",
        "stop_pct": -0.20,
        "markets": set(), "fav_min": 0.0,
        "min_mp": 0.0, "min_odds": 1.18,
        "combo_cap": 3.50, "max_daily": 2, "max_open": 5,
        "max_tek": 2, "loss_streak": 4,
        "tek_stake": 0.05, "k3_stake": 0.04,
        "sort": "score",
        "mode": "council", "quorum": 3, "min_families": 2,
        "pas_tolerance_days": 10,
    },
    # ── 😴 SEZON AJANLARI: kayıtlı ama UYKUDA (Ağustos'ta aktive edilecek) ──
    # MODEL_REGISTRY'de 13 model var; iki amiral gemisi burada ajan olarak
    # açıldı ki UNUTULMASIN. dormant=True → kasa hazır, kupon OYNAMAZ.
    # Aktivasyon (Ağustos): dormant kaldır + lig eşleme (T1/E0/SP1...) +
    # model sinyal hattını bağla. Alt-modeller (MONOVOX/DUOVOX/BTTS-*/OU25-*)
    # aktivasyonda filtre/bacak olarak bunlara bağlanır.
    "CARPAN_V1": {
        "retired": True,
        # 🏁 EMEKLİ (ERA-4, 24.10.2026) — ÖLÇÜM: 30 karar kuponunda TOPLAM
        # DÖNÜŞ SIFIR. 3.000 TL yatırıldı, 0 TL geri geldi. Bu bir performans
        # sorunu değil, arıza işareti: en kötü rastgele seçim bile 30 kuponda
        # bir şey tutturur. 1X2_OU kombinesinin fiyatlanması ya da
        # sonuçlandırılması bozuk olabilir; ÖNCE o incelenmeli, sonra ajan
        # yeniden değerlendirilir. Kasayı körü körüne yakmasın diye kapalı.
        # 🎰 ÇARPAN — maç içi korelasyon ajanı (İZOLE)
        # Aday kaynağı YALNIZ market_odds tablosu: iddaa'nın "1 ve Üst"
        # tarzı kombine seçimleri. Adil oran = bileşen çarpımı ÷ korelasyon
        # katsayısı (18.040 maçtan koşullu ölçüldü). iddaa'nın oranı adil
        # oranı ≥%8 aşarsa oynar.
        # Kullanıcı PoC istisnası tanıdı: veri birikir birikmez oynar,
        # ölçüm canlıda yapılır. Diğer ajanlar bu hesaptan HİÇBİR ŞEY
        # okumaz; KONSEY oylamasına da dahil değildir.
        # 🔬 KEŞİF MODU (2026-09-17) — kullanıcı: "kriterleri esnetelim, oynar
        # hale gelsinler." ÖLÇÜLEN GERÇEK (multiplier_agent.py --dagilim):
        # model adil fiyatı iddaa'nın KENDİ bileşen fiyatlarından türettiği
        # için iddaa'yla hemen hep aynı yerde — 1.018 fiyatlı seçimde medyan
        # edge −%16, sıfırın üstünde tek seçim. Eşik bu yüzden NEGATİF: ajan
        # günün EN AZ KÖTÜ kombinelerini oynar. BEKLENEN ROI NEGATİFTİR; amaç
        # kâr değil KANIT: "modelin en iyi bulduğu kombine gerçekte fiyatı
        # yeniyor mu?" (SİMETRİ, KAVŞAK, BANT aynı kurala bağlı.)
        # ÖN KAYITLI KARAR (ajan başına 60 bahiste — sonuç görülmeden):
        #   gerçekleşen ROI, modelin öngördüğü ortalama edge'in 5 puan
        #   ALTINDA → model kombineyi yanlış fiyatlıyor, keşif kapanır;
        #   ÜSTÜNDE VE CLV > 0 → sıralama bilgi taşıyor, sürer.
        "name": "KOMBO (maç içi korelasyon — 1X2 × A/Ü) · keşif",
        "model": "SKOR-SUREKLI",
        "stop_pct": -0.30,
        "markets": set(), "fav_min": 0.0,
        "min_mp": 0.0, "min_odds": 2.50, "max_odds": 40.0,
        "combo_cap": 99.0, "max_daily": 2, "max_open": 6,
        "max_tek": 2, "loss_streak": 99,          # yüksek varyans: mola yok
        "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "score", "takim": "kirmizi", "mode": "multiplier",
        "combo_market": "1X2_OU", "min_edge": -0.06, "residual_gate": True,
        "pas_tolerance_days": 30,                 # veri birikene dek sabır
    },
    "SIMETRI_V1": {
        # 🔺 SİMETRİ — ALT/ÜST × KG kombinesi. KIRMIZI TAKIM'ın en güçlü
        # kartı: ölçülen korelasyon 0.33 ile 1.97 arasında (4.261 maç).
        # "ALT ve YOK" gerçekte çarpımın 1.97 katı; "ÜST ve YOK" 0.40'ı.
        # Bu, tüm kombo pazarları içinde en keskin ayrışma.
        "name": "SİMETRİ (A/Ü × KG korelasyonu) · keşif",
        "model": "SKOR-SUREKLI",
        "stop_pct": -0.30,
        "markets": set(), "fav_min": 0.0,
        "min_mp": 0.0, "min_odds": 2.20, "max_odds": 30.0,
        "combo_cap": 99.0, "max_daily": 2, "max_open": 6,
        "max_tek": 2, "loss_streak": 99,
        "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "score", "takim": "kirmizi", "mode": "multiplier",
        "combo_market": "OU_BTTS", "min_edge": -0.06, "residual_gate": True,
        "pas_tolerance_days": 30,
    },
    "KAVSAK_V1": {
        # ✖️ KAVŞAK — 1X2 × KG kombinesi. "0 ve VAR" (beraberlik + karşılıklı
        # gol) korelasyonu 1.44'e çıkıyor: beraberlikler çoğunlukla 1-1/2-2.
        # "0 ve YOK" ise 0.44 — 0-0 nadir. Beraberliği TEK BAŞINA oynamak
        # kaybettiriyor (ölçüldü: her segmentte −%12/−%21) ama KG ile
        # birleştirilince korelasyon değeri doğuyor.
        "name": "KAVŞAK (1X2 × KG korelasyonu) · keşif",
        "model": "SKOR-SUREKLI",
        "stop_pct": -0.30,
        "markets": set(), "fav_min": 0.0,
        "min_mp": 0.0, "min_odds": 2.50, "max_odds": 35.0,
        "combo_cap": 99.0, "max_daily": 2, "max_open": 6,
        "max_tek": 2, "loss_streak": 99,
        "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "score", "takim": "kirmizi", "mode": "multiplier",
        "combo_market": "1X2_BTTS", "min_edge": -0.06, "residual_gate": True,
        "pas_tolerance_days": 30,
    },
    "BANT_V1": {
        # 🥅 BANT — GOLLER bantları (0-1 / 2-3 / 4-5 / 6+). YEDEK: veri bekliyor.
        # Ölçüldü: toplam gol dağılımı Poisson'a uyuyor (0.95-1.02), yani
        # dağılımdan gelen açık YOK. Ama bant FİYATLARI hiç test edilmedi —
        # TOTAL_GOALS oranları yeni toplanmaya başladı. Yeterli veri birikince
        # PoC çerçevesinden geçirilip aktive/reddedilecek.
        # 🔬 KEŞİF (2026-09-17, CARPAN notuna bak): TOTAL_GOALS'ta en iyi
        # bant bile −%11,5 — model iddaa'nın bant fiyatını hiç geçemiyor.
        # Eşik −%12 ve günde TEK bahis: en pahalı keşif bu, hacmi dar tutuldu.
        "name": "BANT (gol aralıkları — Poisson adil fiyat) · keşif",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: n=19 · isabet %0,0 · getiri −%100
        "model": "SKOR-SUREKLI",
        "stop_pct": -0.30, "markets": set(), "fav_min": 0.0,
        "min_mp": 0.0, "min_odds": 3.00, "max_odds": 40.0,
        "combo_cap": 99.0, "max_daily": 1, "max_open": 5,
        "max_tek": 1, "loss_streak": 99,
        "tek_stake": 0.05, "k3_stake": 0.05, "sort": "score",
        "takim": "kirmizi", "mode": "multiplier", "combo_market": "TOTAL_GOALS", "min_edge": -0.12,
        "pas_tolerance_days": 60,
    },
    "DEVRE_V1": {
        # ⚠️ KEŞİFE ALINMADI (2026-09-17): kupon kapatma (paper_engine.
        # _determine_outcome) İY/MS pazarını TANIMIYOR — "2/2" gibi bir seçim
        # VOID yazılır, bahis ölçülemez. iddaa maç kartı ilk yarı skorunu
        # veriyor (h.sfh / a.sfh); önce yarı skoru toplanıp kapanış kuralı
        # yazılmalı. Eşik o zamana dek eski yerinde (oynamaz).
        # ⏱ DEVRE — İLK YARI pazarları. YEDEK: SONUÇ verisi eksik.
        # 18.059 maçın HİÇBİRİNDE yarı skoru yok (home_score_ht boş).
        # HT oranlarını topluyoruz; yarı skorları da toplanınca test edilecek.
        "name": "DEVRE (ilk yarı — Poisson adil fiyat)",
        "model": "SKOR-SUREKLI",
        "stop_pct": -0.30, "markets": set(), "fav_min": 0.0,
        "min_mp": 0.0, "min_odds": 2.00, "max_odds": 35.0,
        "combo_cap": 99.0, "max_daily": 2, "max_open": 5,
        "max_tek": 2, "loss_streak": 99,
        "tek_stake": 0.05, "k3_stake": 0.05, "sort": "score",
        "takim": "kirmizi", "mode": "multiplier", "combo_market": "HT_FT", "min_edge": 0.10,
        "pas_tolerance_days": 60,
    },
    "TRIVOX_V1": {
        # 🔄 ERA-4 (24.10.2026) — GERİ ÇAĞRILDI. Emeklilik kararı ERA-3
        # tasfiyesinde verilmişti ama o karar BOZUK SAYILARA dayanıyordu:
        # lig P&L'i kasa alanlarından hesaplanıyordu ve kadro dışı bırakma
        # işlemi o alanları değiştirdiği için yüzdeler anlamsızdı (EUVOX
        # +232 TL kârdayken -%100 görünüyordu). Ciro bazlı ölçümde bu
        # ajanların bir kısmı ARTIDA çıktı — TERS +%14,1 · ERKENKUŞ +%10,0.
        # Hipotez ve filtreler aynen korundu; yalnız karne sıfırlandı.
        # 🏁 EMEKLİ (29 Ağu 2026) — GERİYE DÖNÜK TEST KARARI.
        # 2.884 Süper Lig maçı / 9 sezon (2017-2026, Pinnacle kapanış) motor
        # sinyalleriyle yeniden oynatıldı; her oran iddaa fiyatına çevrildi
        # (×0.880, marj 3.5% → 17.6%). SONUÇ: iddaa fiyatlarıyla TEK BİR
        # kârlı hücre yok. En iyi: 1X2 mp 0.55-0.62 → +0.04% (n=89) ve
        # dönemler arası işaret değiştiriyor (eğitim +6.5%, sınav −13.9%).
        # Ayrıca "halk büyükleri şişirir → terslesek" hipotezi de çürüdü:
        # büyükleri terslemek −31% ile −36%. Motorun Pinnacle fiyatlarında
        # ~+5% becerisi var, ama iddaa marjı onu tamamen yiyor.
        # Karar: T1 tek başına uzmanlık alanı değil; slot boşaltıldı.
        "name": "TRIVOX (emekli — T1'de kanıtlanmış edge yok)",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: n=5 · lig kapsamı T1, fiilen oynamıyor
        # ⚠️ MODEL BEYANI — ajanlar hangi modeli kullandığını söylemiyordu.
        # Sonuç: model kaydı (MODEL_REGISTRY) canlı sistemle bağını
        # kaybetti ve sessizce yalancı hale geldi. Denetimde bulundu:
        # 5 model "VALIDATED" ama hiç bahis yapmamış, EUVOX "DEPRECATED"
        # ama canlı oynuyor. Eşleme ajan ADINDAN tahmin ediliyordu.
        # Bu alan tahmini kanıta çevirir. audit_model_registry.py okur.
        "model": "TRIVOX",
        "stop_pct": -0.15, "leagues": {"T1"},
        "markets": {"KG_YOK", "UST_25"}, "fav_min": 0.72,
        "min_mp": 0.66, "min_odds": 1.20,
        "combo_cap": 3.00, "max_daily": 2, "max_open": 4,
        "max_tek": 1, "loss_streak": 3,
        "tek_stake": 0.05, "k3_stake": 0.04, "sort": "safety",
    },
    "EUVOX_V1": {
        "name": "EUVOX (Avrupa uzmanı — SEZONDA, motor-v1)",
        "model": "EUVOX",
        "stop_pct": -0.15, "leagues": {"SP1", "I1", "F1", "D1", "E0"},
        "markets": {"KG_YOK", "UST_25", "ALT_25"}, "fav_min": 0.68,
        "min_mp": 0.64, "min_odds": 1.22,
        # 📈 HACİM (19.09): günde 10 · açık 10 · tek 5 (eski 1/2 oranı).
        # (Önceki: günde 2 · açık 4 · tek 1.)
        "combo_cap": 3.00, "max_daily": 10, "max_open": 10,
        "max_tek": 5, "loss_streak": 3,
        "tek_stake": 0.05, "k3_stake": 0.04, "sort": "safety",
    },

    # ══════════════════════════════════════════════════════════════
    # ══════════════════════════════════════════════════════════════
    # 🟢 TOTO TAKIM — Süper Toto modelini İDDAA'da oynat
    # ══════════════════════════════════════════════════════════════
    # O haftanın 15 Toto maçı iddaa'da da var. Toto'nun olasılık modeli
    # (Elo · Form · H2H · Kadro · Piyasa pazarı) iddaa fiyatından BAĞIMSIZ
    # bir görüş üretiyor; fiyatla ayrıştığı yerde kenar olabilir.
    #
    # ⚠️ BU TAKIM NEDEN FARKLI: ölçtük (24.10.2026), BetAgents ajanlarının
    # model_prob'u `_vig_strip(fiyat)` — kendi fiyatının marjsızı. Kendi
    # fiyatını tekrar eden modelin kenarı YAPISAL OLARAK EKSİDİR
    # (edge = -raw·(S-1)/S, 1.252 bahsin 1.252'sinde doğrulandı). Toto'nun
    # P'si fiyattan türetilmiyor. Projede ilk kez gerçek kenarın OLABİLECEĞİ
    # yer burası — "olabileceği", olduğu değil.
    #
    # İki görüş, iki ajan, bir kontrol. Toto pazarının fiyatı PİYASA ajanına
    # demirli (servetin %68'i kulüpte, %53'ü millide — çünkü en isabetli o).
    # TOTOCU o demirli fiyatı kullanır (muhafazakâr), AYKIRI PİYASA'yı
    # çıkarıp kalanları kullanır (agresif). Hangisinin doğru olduğunu
    # bilmiyoruz; bilmediğimizi bilerek kurmak, birini seçip haklı çıkmayı
    # ummaktan iyidir.
    "TOTOCU_V1": {
        "name": "TOTOCU (Toto modeli · EN ÇOK İSABET) · keşif",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: n=0 — hiç bahis açmadı
        "takim": "toto", "mode": "toto", "model": "TOTO-PAZAR",
        "toto_hedef": "isabet", "toto_min_kenar": 0.03,
        "hipotez":
            "O haftanın Toto maçlarında, Toto modelinin EN OLASI dediği sonucu "
            "oyna — kenarı artı olmak şartıyla. Hedef en yüksek isabet. "
            "Doğru eşik '%70 isabet' değil, İSABET > 1/ORAN: 1,24 oranda "
            "başabaş için %80,6 gerekir. Bu ajan kısa oranı sever ve o yüzden "
            "eşiği yüksektir.",
        "emeklilik":
            "60 bahis sonra: isabet, ortalama 1/oran'ı geçmiyorsa model "
            "fiyattan iyi bilmiyor demektir — ajan kapanır.",
        "markets": {"1X2"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.20, "max_odds": 6.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 10, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },
    "KAZANC_V1": {
        "name": "KAZANÇ (Toto modeli · EN ÇOK GETİRİ) · keşif",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: n=0 — hiç bahis açmadı
        "takim": "toto", "mode": "toto", "model": "TOTO-PAZAR",
        "toto_hedef": "getiri", "toto_min_kenar": 0.03,
        "hipotez":
            "Aynı 15 maç, aynı model — ama en olası sonucu değil, beklenen "
            "getirisi (p × oran) EN YÜKSEK sonucu oyna. 'En çok isabet' ile "
            "'en çok kazanç' AYNI ŞEY DEĞİLDİR: isabet kısa oranı, getiri "
            "uzun oranı sever. Hangisinin daha iyi olduğunu ancak TOTOCU ile "
            "yan yana ölçerek öğreniriz — bu ajan o karşılaştırmanın öbür ucu.",
        "emeklilik":
            "60 bahis sonra: birim getirisi TOTOCU'yu geçmiyorsa uzun orana "
            "gitmenin karşılığı yok demektir — ajan kapanır.",
        "markets": {"1X2"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.20, "max_odds": 6.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 10, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },
    "AYKIRI_V1": {
        "name": "AYKIRI (piyasadan ayrışma) · EMEKLİ",
        "retired": True,
        # 🏁 EMEKLİ (01.11.2026) — HİPOTEZ YANLIŞTI, ölçüm değil.
        # AYKIRI piyasadan EN ÇOK AYRIŞAN tarafı seçiyordu. Bu TOTO mantığı:
        # parimutuel oyunda ikramiye paylaşıldığı için kalabalıktan ayrılmak
        # başlı başına değerlidir. iddaa SABİT ORANLIDIR — havuz paylaşılmaz,
        # kimse senin kuponunu seyreltmez. Orada ayrışmanın değeri SIFIRDIR;
        # tek değerli şey isabettir. Kategori hatasıydı.
        # Yerine KAZANC_V1 geldi: aynı maçlar, aynı model, ama hedef beklenen
        # getiriyi maksimize etmek — ayrışmayı değil.
        "takim": "toto", "mode": "toto", "model": "TOTO-BAGIMSIZ",
        "toto_hedef": "getiri", "toto_min_kenar": 0.08,
        "hipotez": "(emekli — iddaa'da ayrışmanın değeri yok)",
        "emeklilik": "Kapandı: hipotez kategori hatasıydı.",
        "markets": {"1X2"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.20, "max_odds": 6.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 10, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },
    "TOTO_KONTROL_V1": {
        "name": "TOTO KONTROL (aynı maçlar, rastgele taraf) · kontrol",
        "takim": "toto", "mode": "toto", "model": "TOTO-KONTROL",
        "toto_hedef": "rastgele", "toto_min_kenar": -9.0,
        "hipotez":
            "Hipotez YOK. AYNI Toto maçlarında rastgele taraf oynar. Bu ayrım "
            "şart: TOTOCU ya da KAZANÇ kazanırsa sebebi 'Toto modeli iyi' mi, "
            "yoksa 'Toto maçları zaten iyi fiyatlı' mı? Kontrol bunu ayırır.",
        "emeklilik": "Kapanmaz — kontrol çizgisidir.",
        "markets": {"1X2"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.20, "max_odds": 6.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 10, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "score", "stop_pct": -0.99, "pas_tolerance_days": 14,
    },

    # ══════════════════════════════════════════════════════════════
    # ⚫ SİSTEM TAKIM — N/M sistem kuponları
    # ══════════════════════════════════════════════════════════════
    # Matematiği 02_VERI/sistem.py'de, ölçümüyle birlikte. Özeti:
    # SİSTEM KENARI ÇARPAR, İKİ YÖNDE DE. Kenar yoksa hiçbir k bir şey
    # katmaz (fark tam 0,000); marj varken k büyüdükçe kötüleşir; kenar
    # varsa k büyüdükçe iyileşir — 1 puanlık kenar 5/5'te 6,2 puana çıkar.
    #
    # Dolayısıyla bu takım bir KENAR KAYNAĞI DEĞİL, KALDIRAÇTIR. Ölçtük
    # (24.10.2026): bugün hiçbir ajan kendi fiyatını geçmiyor, yani sistem
    # bugün kaybı büyütür. Takım, gerçek kenarı olan bir ajan çıktığı gün
    # hazır olsun diye kuruluyor ve o güne kadar kendi kontrolüyle ölçülüyor.
    #
    # ⚠️ Bir "sistem" C(n,k) KUPON demektir. 4/5 → 5 kupon. max_daily kupon
    # sayar, sistem sayısını değil; limitler buna göre verildi.
    "KALDIRAC_V1": {
        "name": "KALDIRAÇ (4/5 sistem — kenarı üsle) · keşif",
        # 🗄 ARŞİV (15.11.2026, kullanıcı: "kalmasınlar o zaman").
        # ⚠️ Bu ajan KENDİ EMEKLİLİK ŞARTIYLA kapandı, keyfî değil:
        # "kenar taşımıyorsa marjı üsler... kenarın VAR OLUP OLMADIĞINI
        #  büyüteçle sorar" → cevap: YOK.
        # Ölçüldü (n=377, üç ayrı tabanla — adil_taban.py):
        #     ham 1/oran   −12,5p (z=−5,72)
        #     oransal      − 1,2p
        #     üs (power)   − 7,6p (z=−3,29)
        #     ampirik      − 1,5p   · takım toplamı −4,1p (z=−2,09)
        # Üs ve ham tabanda anlamlı eksi; hiçbir tabanda artı değil.
        # Hipotez "sistem kenarı üsler" idi; kenar olmayınca marjı üsledi.
        "retired": True,
        "takim": "sistem", "mode": "sistem", "model": "SISTEM",
        "sistem_n": 5, "sistem_k": 4,
        "hipotez":
            "Motorun en yüksek güvenli 5 ayağı gerçekten kenar taşıyorsa, 4/5 "
            "sistemi o kenarı üsler. Taşımıyorsa marjı üsler. Bu ajan, kenarın "
            "VAR OLUP OLMADIĞINI büyüteçle sorar.",
        "emeklilik":
            "60 sistemden sonra: dönüş/TL, aynı ayakların tekli kontrolünü "
            "geçmiyorsa kenar yok demektir — ajan kapanır.",
        "markets": set(), "fav_min": 0.0, "min_mp": 0.62,
        "min_odds": 1.25, "max_odds": 2.20,
        "combo_cap": 99.0, "max_daily": 5, "max_open": 15, "max_tek": 0,
        "loss_streak": 99, "tek_stake": 0.0, "k3_stake": 0.0,
        "sort": "score", "stop_pct": -0.35, "pas_tolerance_days": 14,
    },
    "SIGORTA_V1": {
        "name": "SİGORTA (2/4 sistem — varyans yastığı) · keşif",
        # 🗄 ARŞİV (15.11.2026, kullanıcı: "kalmasınlar o zaman").
        # Kendi şartı: "tekli kontrole göre dönüş/TL farkı −5 puandan
        # kötüyse yastık pahalıya geliyor demektir — ajan kapanır."
        # Ölçüldü (n=216): ham −15,2p (z=−5,17) · üs −10,3p (z=−3,29) ·
        # ampirik −5,2p. Hipotez zaten "beklenen değeri ARTIRMAZ" diyordu;
        # yastığın bedeli ölçüldü ve eşiğin kötü tarafında.
        "retired": True,
        "takim": "sistem", "mode": "sistem", "model": "SISTEM",
        "sistem_n": 4, "sistem_k": 2,
        "hipotez":
            "Düşük k, ödeme sıklığını yükseltir: 4 ayakta 2'si tutsa para "
            "döner. Beklenen değeri ARTIRMAZ (matematik bunu yasaklıyor) ama "
            "kasanın hayatta kalma süresini uzatır — ölçüm için gereken n'e "
            "ulaşmak kasa tükenmeden mümkün olsun diye.",
        "emeklilik":
            "60 sistemden sonra: tekli kontrole göre dönüş/TL farkı -5 puandan "
            "kötüyse yastık pahalıya geliyor demektir — ajan kapanır.",
        "markets": set(), "fav_min": 0.0, "min_mp": 0.58,
        "min_odds": 1.30, "max_odds": 2.60,
        "combo_cap": 99.0, "max_daily": 6, "max_open": 18, "max_tek": 0,
        "loss_streak": 99, "tek_stake": 0.0, "k3_stake": 0.0,
        "sort": "score", "stop_pct": -0.35, "pas_tolerance_days": 14,
    },
    "SISTEM_JOKER_V1": {
        "name": "SİSTEM JOKER (rastgele 4/5) · kontrol",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kararı): "sistemde jokeri
        # çıkar, diğer ikisi kalsın". n=216 · getiri −%21,8.
        # ⚠️ Bununla SİSTEM takımının rastgele kontrol çizgisi
        # kalmadı: KALDIRAÇ ve SİGORTA artık yalnız başabaşa karşı
        # ölçülebilir, "rastgeleyi geçiyor mu" sorusu cevapsız.
        "takim": "sistem", "mode": "sistem", "model": "SISTEM",
        "sistem_n": 5, "sistem_k": 4, "rastgele": True,
        "hipotez":
            "Hipotez YOK — kontrol çizgisi. Ayaklar rastgele seçilir, sistem "
            "şekli diğerleriyle aynıdır. KALDIRAÇ bunu geçemiyorsa seçim "
            "becerisi değil, sistem şeklinin kendisi ölçülmüş olur.",
        "emeklilik": "Kapanmaz — kontrol çizgisidir.",
        "markets": set(), "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.25, "max_odds": 2.20,
        "combo_cap": 99.0, "max_daily": 5, "max_open": 15, "max_tek": 0,
        "loss_streak": 99, "tek_stake": 0.0, "k3_stake": 0.0,
        "sort": "score", "stop_pct": -0.99, "pas_tolerance_days": 14,
    },

    # 🎯 KUPON TAKIMI — montaj katmanı (kullanıcı kararı 15.11.2026)
    # ══════════════════════════════════════════════════════════════
    # Kullanıcı: "Kupon master bence ajan olmalı, diğer ajanlarla iş
    # birliği daha rahat yapar."
    #
    # ⚠️ BU AJANLAR MAÇ SEÇMEZ. Başka ajanların açık pozisyonlarından
    # HEDEF ORANA oturan kombinasyon kurarlar. Bu yüzden kendi takımında
    # durur: lig tablosunda seçici ajanlarla yan yana sıralamak elma-armut
    # karşılaştırması olurdu. (SİSTEM takımı da aynı yapıda.)
    #
    # ⚠️ ÇİFT SAYIM: ERKENKUŞ kendi bahsini açar, KUPON MASTER aynı seçimi
    # kuponuna koyabilir — aynı görüş deftere iki kez girer ve toplam risk
    # olduğundan büyük görünür. Bu kabul edilmiş bir maliyet; kupon
    # takımının kasası AYRI okunur.
    "KUPON_MASTER_V1": {
        "name": "KUPON MASTER (hedef orana montaj)",
        "takim": "kupon", "mode": "master", "model": "MONTAJ",
        "master_rastgele": False,
        "hipotez":
            "Sahadaki ajanların seçimlerinden, hedef efektif orana "
            "(1,80) oturan EN YÜKSEK İSABETLİ kombinasyonu kur. İddia "
            "yeni bir maç bilgisi DEĞİL: aynı havuzdan daha iyi monte "
            "etmek. Kontrol çizgileri kupona alınmaz, aynı maçtan iki "
            "ayak konmaz, tek ajandan en çok 2 ayak girer.",
        "emeklilik":
            "60 kupon sonra: birim getirisi KUPON İKİZ'i (rastgele "
            "montaj) geçmiyorsa seçimin değeri yok — montaj kuralı "
            "herhangi bir kombinasyondan iyi değil demektir.",
        "combo_cap": 99.0, "max_daily": 3, "max_open": 12, "max_tek": 0,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
        "markets": set(), "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.01, "max_odds": 99.0,
    },
    "KUPON_GENIS_V1": {
        # 🧪 DENEY (kullanıcı 28.11.2026): "kendini sınırlıyor olabilir,
        # bu sınırı da kaldıralım; riskleri projeye göre alabilir ama
        # başarıyı ölçelim."
        # Sınır KALDIRILMADI, ÖLÇÜLEBİLİR HALE GETİRİLDİ: Master dar
        # kalıyor, bu varyant geniş koşuyor, ikisi yan yana ölçülüyor.
        "name": "KUPON GENİŞ (geniş havuz · deney)",
        "takim": "kupon", "mode": "master", "model": "MONTAJ",
        "master_rastgele": False, "gizli_lig": True,
        # ⚠️ ASIL FARK HAVUZ. Master havuzu ajan olasılığına göre
        # sıralayıp 18'de kesiyor; sonuç olarak AĞIR FAVORİ DIŞINA HİÇ
        # bakmıyor (ayak başına ort. oran 1,18). Havuz 40'a çıkınca ayak
        # başına oran 1,30'a yükseliyor ve kupon sayısı ikiye katlanıyor.
        # Maks ayak 4'te kalıyor: 5'te süre 1,1 sn → 7,1 sn çıkıyor ve
        # çıktı değişmiyor (ölçüldü) — saatlik işi şişirmeye değmez.
        "master_sinirlar": {"havuz_boyu": 40, "ajan_tavan": 4,
                            "kupon_ici_tavan": 3, "oran_tavan_kat": 1.35},
        "master_maks_ayak": 4,
        "hipotez":
            "Master'ın dar havuzu (18, olasılığa göre sıralı) onu ağır "
            "favoriye hapsediyor olabilir. Havuz genişlerse daha pahalı "
            "ayaklar da değerlendirilir ve hedef orana daha az ayakla "
            "ulaşılır — marj her ayakta yeniden alındığı için AZ AYAK "
            "daha az marj demektir. Hipotez: geniş havuz, aynı hedefte "
            "dar havuzdan iyi dönüş verir.",
        "emeklilik":
            "60 kupondan sonra: dönüş/TL Master'ınkini geçmiyorsa sınır "
            "gevşetmesi işe yaramıyor demektir — varyant kapanır, Master "
            "dar haliyle kalır.",
        "combo_cap": 99.0, "max_daily": 3, "max_open": 12, "max_tek": 0,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
        "markets": set(), "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.01, "max_odds": 99.0,
    },
    "KUPON_IKIZ_V1": {
        "name": "KUPON İKİZ (rastgele montaj · kontrol)",
        "takim": "kupon", "mode": "master", "model": "KONTROL",
        "master_rastgele": True, "gizli_lig": True,
        "hipotez":
            "Ajan DEĞİL, KUPON MASTER'ın taban çizgisi. Aynı havuzdan, "
            "aynı hedef orana oturan kombinasyonlardan RASTGELE seçer. "
            "Asıl soru 'Kupon Master kâr etti mi' değil — "
            "'AKILLI MONTAJ HERHANGİ BİR MONTAJDAN İYİ Mİ?' 1,80'e "
            "oturan onlarca kombinasyon var; seçimin değeri yalnız buna "
            "karşı ölçülür.",
        "emeklilik": "Kontrol çizgisi emekli edilmez.",
        "combo_cap": 99.0, "max_daily": 3, "max_open": 12, "max_tek": 0,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
        "markets": set(), "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.01, "max_odds": 99.0,
    },

    # 🔫 SWAT TAKIMI — İLK YARI pazarları (kullanıcı kararı 08.11.2026)
    # ══════════════════════════════════════════════════════════════
    # Kullanıcı: "SoccersAPI dene ama karıştırma, diğer ajanlar veya
    # modeller yeni bir TAKIM kur buna odaklansın."
    #
    # NEDEN İLK YARI — ölçüldü (01.11.2026, market_odds · 4.688 maç):
    #     İY Maç Sonucu    %77,5 maçta açık   marj %16,6
    #     İY Alt/Üst 1.5   %63,1              marj %16,4
    #     İY Alt/Üst 0.5   %44,5              marj %15,8 ← ölçülen EN UCUZ
    #     İY/MS            %22,2              marj %26,4 ← OYNANMAZ
    # Fiyatlar zaten elimizde; eksik olan tek şey ilk yarı SKORU.
    # Onu SWAT kendi hattından getiriyor (12_SWAT), matches_v2'ye yazmadan.
    #
    # ⚠️ NEDEN MODEL YOK: elimizde hiç ilk yarı geçmişi yok, dolayısıyla
    # kalibre edilecek bir şey de yok. Model uydurmak yerine ilk iş
    # ÖLÇMEK: ilk yarı pazarı kalibre mi, değilse hangi yöne sapıyor?
    # KESKİN kısa tarafı, GÖLGE uzun tarafı oynar; ikisi de JOKER'e karşı
    # ölçülür. Üçü birlikte tek soruyu cevaplar. Model ancak bu ölçümden
    # sonra kurulabilir — bu projede ters sıra üç kez hataya yol açtı.
    "KESKIN_V1": {
        "name": "KESKİN (İY Alt/Üst · KISA taraf)",
        "takim": "swat", "mode": "swat", "model": "SWAT-ILKYARI",
        "swat_pazar": ("HT_OU0.5", "HT_OU1.5"), "swat_taraf": "kisa",
        "hipotez":
            "İlk yarı Alt/Üst pazarında piyasanın FAVORİ gördüğü tarafı "
            "oyna. Kenar iddiası YOK: bu bir ölçüm ajanı. Kısa taraf "
            "sistematik olarak marjdan daha az kaybediyorsa ilk yarı "
            "pazarı favori lehine yanlı demektir; daha çok kaybediyorsa "
            "tersi. İkisi de bilgi.",
        "emeklilik":
            "60 bahis sonra: GÖLGE ve SWAT JOKER ile arasında ölçülebilir "
            "fark yoksa üç ajan tek ajandır, ikisi kapanır.",
        "markets": {"IY_ALT_UST"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.10, "max_odds": 6.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 12, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },
    "GOLGE_V1": {
        "name": "GÖLGE (İY Alt/Üst · UZUN taraf)",
        "takim": "swat", "mode": "swat", "model": "SWAT-ILKYARI",
        "swat_pazar": ("HT_OU0.5", "HT_OU1.5"), "swat_taraf": "uzun",
        "hipotez":
            "KESKİN'in tam karşı tarafı. Aynı maç, aynı pazar, zıt seçim. "
            "Bu çift bilerek kuruldu: ikisinin getirisi arasındaki fark, "
            "ilk yarı pazarının yanlılığının DOĞRUDAN ölçüsüdür ve "
            "marjdan arındırılmış olarak okunabilir.",
        "emeklilik":
            "60 bahis sonra: KESKİN ile arasında fark yoksa pazar "
            "kalibredir ve iki ajan da kapanır.",
        "markets": {"IY_ALT_UST"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.10, "max_odds": 6.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 12, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },
    "SWAT_JOKER_V1": {
        "name": "SWAT JOKER (İY · RASTGELE kontrol)",
        "takim": "swat", "mode": "swat", "model": "KONTROL",
        "swat_pazar": ("HT_OU0.5", "HT_OU1.5"), "swat_taraf": "rastgele",
        "hipotez":
            "Ajan DEĞİL, TABAN ÇİZGİSİ. Aynı havuzdan rastgele seçer. "
            "Her takımın KENDİ kontrolü olmalı: JOKER'i başka pazardan "
            "ödünç almak farklı marjları karşılaştırmak olurdu ve ilk "
            "yarı pazarının marjı (%15,8-16,4) maç sonundan farklı.",
        "emeklilik": "Kontrol çizgisi emekli edilmez.",
        "markets": {"IY_ALT_UST"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.10, "max_odds": 6.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 12, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },

    # 🟡 SARI TAKIM — ÇİFTE ŞANS (kullanıcı kararı 01.11.2026)
    # ══════════════════════════════════════════════════════════════
    # Kullanıcı: "Elimizdeki ajanlara değil farklı bir pazar kuralım,
    # SARI takım YEŞİL takım gibi takımlar kurarak dağıtabilirsin."
    #
    # NEDEN ÇİFTE ŞANS — ÖLÇÜLDÜ (01.11.2026, 157 maç):
    # "1 veya 2"ye oynamak, 1 ve 2'ye orantılı oynamakla TAM eşdeğerdir
    # (sentetik oran = 1/(1/o1 + 1/o2)). İkisi arasındaki fark tahmin
    # değil, aritmetiktir. Ölçüm:
    #     "12" bacağı  : 149/157 maçta (%95) DAHA İYİ · ort +%0,94 · en iyi +%2,42
    #     "1X" bacağı  :  85/157 · ort −%0,11 (fark yok)
    #     "X2" bacağı  :  27/157 · ort −%1,47 (DAHA KÖTÜ)
    # Bu arbitraj DEĞİL — marjı yenmiyor. Ama bedava bir iyileştirme:
    # beraberlik dışı pozisyon Çifte Şans'tan alınmalı, 1X2 ikilisinden
    # değil. "X2" ise tersine Çifte Şans'tan ALINMAMALI.
    # Fiyat kaynağı market_odds (pazar defteri) — 4.514 maçta DC var.
    "KALKAN_V1": {
        "name": "KALKAN (Çifte Şans · sentetikten ucuz olanı)",
        "takim": "sari", "mode": "pazar", "model": "PAZAR-DEFTERI",
        "pazar_kod": "DC", "pazar_bacak": ("1 ve 0", "1 ve 2"),
        "pazar_min_fark": 0.002,
        "hipotez":
            "Çifte Şans, aynı maçın 1X2 ikilisinden daha iyi ödüyorsa oyna. "
            "Karşılaştırma modelle değil ARİTMETİKLE yapılır: sentetik oran "
            "1/(1/o_a + 1/o_b). Ölçüldü: '12' bacağı 157 maçın 149'unda "
            "sentetikten iyi (+%0,94). '0 ve 2' bacağı OYNANMAZ — ölçümde "
            "sistematik olarak kötü (−%1,47), onu almak gerekirse 1X2 "
            "ikilisinden alınır.",
        "emeklilik":
            "60 bahis sonra: birim getirisi SARI JOKER'i geçmiyorsa, "
            "sentetikten ucuz olanı seçmek bir şey katmıyor demektir.",
        "markets": {"CIFTE_SANS"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.10, "max_odds": 3.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 10, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },
    "SARI_JOKER_V1": {
        "name": "SARI JOKER (Çifte Şans · RASTGELE kontrol)",
        "takim": "sari", "mode": "pazar", "model": "KONTROL",
        "pazar_kod": "DC", "pazar_bacak": ("1 ve 0", "1 ve 2", "0 ve 2"),
        "pazar_rastgele": True,
        "hipotez":
            "Ajan DEĞİL, TABAN ÇİZGİSİ. Aynı havuzdan RASTGELE seçer. "
            "KALKAN bunu geçemiyorsa 'sentetikten ucuzu seç' kuralının "
            "hiçbir değeri yok demektir — sıralamada kaçıncı olduğu "
            "önemli değil. Her takımın kendi kontrolü olmalı; JOKER'i "
            "başka pazardan ödünç almak farklı marjları karşılaştırmak "
            "olurdu.",
        "emeklilik": "Kontrol çizgisi emekli edilmez.",
        "markets": {"CIFTE_SANS"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.10, "max_odds": 3.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 10, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },

    # 🟢 YEŞİL TAKIM — UCUZ ÇİZGİ (A/Ü 1.5 ve 3.5)
    # ══════════════════════════════════════════════════════════════
    # NEDEN BU İKİ ÇİZGİ — ÖLÇÜLDÜ (01.11.2026, market_odds):
    #     A/Ü 1.5   %15,9 marj   (en ucuz sonuçlanabilir pazar)
    #     A/Ü 3.5   %16,1
    #     A/Ü 2.5   %16,6        ← ajanların hâlihazırda oynadığı çizgi
    #     1X2       %16,8
    #     Handikap  %22,4        ← bu yüzden handikap takımı KURULMADI:
    #                              ajanı baştan 5,6 puan geride başlatırdı
    # Hipotez AÇIKÇA bir "beceri" iddiası değil, BEDEL iddiasıdır: ajanlar
    # ölçülen hâliyle fiyatı yenmiyor, yalnız marjı ödüyor. Marj 0,7 puan
    # ucuzsa getiri 0,7 puan iyi olmalı. Bu, 2.5 çizgisini oynayan ajanlara
    # karşı KONTROLLÜ bir karşılaştırmadır.
    "CIZGI_V1": {
        "name": "ÇİZGİ (A/Ü 1.5 · en ucuz pazar)",
        "takim": "yesil", "mode": "pazar", "model": "PAZAR-DEFTERI",
        "pazar_kod": "OU1.5", "pazar_bacak": ("Alt", "Üst"),
        "hipotez":
            "A/Ü 1.5 çizgisi ölçülen EN UCUZ sonuçlanabilir pazar (%15,9 "
            "marj, 2.5 çizgisi %16,6). Aynı yaklaşım, daha düşük bedel. "
            "Bu bir beceri iddiası değil: eğer ajanlar yalnız marjı "
            "ödüyorsa, 0,7 puan ucuz pazarda getiri 0,7 puan iyi olmalı.",
        "emeklilik":
            "60 bahis sonra: birim getirisi A/Ü 2.5 oynayan ajanlardan "
            "ucuzluk kadar bile iyi değilse, pazar seçiminin karşılığı yok.",
        "markets": {"ALT_UST"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.10, "max_odds": 6.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 10, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },
    "ESIK_V1": {
        "name": "EŞİK (A/Ü 3.5 · uzak çizgi)",
        "takim": "yesil", "mode": "pazar", "model": "PAZAR-DEFTERI",
        "pazar_kod": "OU3.5", "pazar_bacak": ("Alt", "Üst"),
        "hipotez":
            "A/Ü 3.5 (%16,1 marj) — 1.5 ile aynı ucuzluk mantığı ama ZIT "
            "rejim: 1.5'te 'Üst', 3.5'te 'Alt' kısa taraftır. İkisini ayrı "
            "ajanlara vermek, ucuzluğun mu yoksa belirli bir tarafın mı "
            "işe yaradığını ayırt etmeyi sağlar.",
        "emeklilik":
            "60 bahis sonra: ÇİZGİ ile arasında fark yoksa iki ajan tek "
            "ajandır, biri kapanır.",
        "markets": {"ALT_UST"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.10, "max_odds": 6.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 10, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },
    "YESIL_JOKER_V1": {
        "name": "YEŞİL JOKER (ucuz çizgi · RASTGELE kontrol)",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: kontrol çizgisi — kullanıcı kararı
        "takim": "yesil", "mode": "pazar", "model": "KONTROL",
        "pazar_kod": "OU1.5", "pazar_bacak": ("Alt", "Üst"),
        "pazar_rastgele": True,
        "hipotez":
            "Ajan DEĞİL, TABAN ÇİZGİSİ. Aynı ucuz pazarda rastgele seçer. "
            "Ucuzluk iddiası doğruysa BU AJAN DA kazanmalı — çünkü iddia "
            "beceri değil bedel iddiasıdır. Yeşil takımın gerçek sınavı "
            "ÇİZGİ'nin JOKER'i geçmesi değil, JOKER'in 2.5 oynayan "
            "ajanlardan iyi olmasıdır.",
        "emeklilik": "Kontrol çizgisi emekli edilmez.",
        "markets": {"ALT_UST"}, "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.10, "max_odds": 6.00,
        "combo_cap": 99.0, "max_daily": 3, "max_open": 10, "max_tek": 3,
        "loss_streak": 99, "tek_stake": 0.05, "k3_stake": 0.05,
        "sort": "edge", "stop_pct": -0.30, "pas_tolerance_days": 14,
    },

    # 🟠 TURUNCU TAKIM — bağımsız skor modeli (kullanıcı kararı 19.09)
    # ══════════════════════════════════════════════════════════════
    # Kaynak: kullanıcının "Kombine Market Fiyatlama" eki. DATA → MODEL →
    # AJAN: turuncu_model (takım gücünden Dixon-Coles skor dağılımı) +
    # turuncu_agent (aday seçimi). Diğer takımlara DOKUNMAZ.
    # ⚠️ MODEL SINAVI GEÇMEDİ (19.09, 2.996 maç, ön kayıtlı): model+piyasa
    # harmanı kapanış fiyatından KÖTÜ (1X2 t=+5,9 · A/Ü t=+3,6); model
    # "piyasadan ≥5 puan yüksek" dediğinde gerçek %23,4 (piyasa %27,2).
    # Kullanıcı yöntemi SAHADA denemek istedi — ajanlar KEŞİF statüsünde,
    # kâğıtta. ÖN KAYITLI KARAR (ajan başına 60 bahiste, sonuç görülmeden):
    #   CLV ort. > 0 VE ROI > −%8 (iddaa marjının yarısı) → sürer
    #   CLV ort. ≤ 0                                     → emekli
    #   arası → 120 bahise uzatılır; 120'de hâlâ arası    → emekli
    # Ölçüm: olcum_defteri TURUNCU_SAHA (her gün).
    "TEMEL_V1": {
        "name": "TEMEL (ana pazarlar — bağımsız skor modeli) · turuncu keşif",
        "takim": "turuncu", "model": "TURUNCU-DC",
        "stop_pct": -0.30, "markets": set(), "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.40, "max_odds": 6.0,
        "combo_cap": 1.0,                   # yalnız TEK — akümülatör yok
        "max_daily": 3, "max_open": 8, "max_tek": 3, "loss_streak": 99,
        "tek_stake": 0.05, "k3_stake": 0.05, "sort": "score",
        "mode": "turuncu", "tur_pazar": ("1X2", "OU2.5", "BTTS"),
        "min_edge": 0.06, "max_edge": 0.25, "pas_tolerance_days": 30,
    },
    "DAR_V1": {
        "name": "DAR (dar kombineler — etkin skor ≤ 2,2) · turuncu keşif",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: n=28 · getiri −%34,5
        "takim": "turuncu", "model": "TURUNCU-DC",
        "stop_pct": -0.30, "markets": set(), "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 2.0, "max_odds": 15.0, "combo_cap": 1.0,
        "max_daily": 2, "max_open": 6, "max_tek": 2, "loss_streak": 99,
        "tek_stake": 0.05, "k3_stake": 0.05, "sort": "score",
        "mode": "turuncu", "tur_pazar": ("1X2_OU", "1X2_BTTS", "OU_BTTS"),
        "etkin_max": 2.2, "min_edge": 0.10, "max_edge": 0.25,
        "pas_tolerance_days": 30,
    },
    "GENIS_V1": {
        "name": "GENİŞ (geniş kombineler — etkin skor ≥ 3) · turuncu keşif",
        "takim": "turuncu", "model": "TURUNCU-DC",
        "stop_pct": -0.30, "markets": set(), "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 2.0, "max_odds": 12.0, "combo_cap": 1.0,
        "max_daily": 2, "max_open": 6, "max_tek": 2, "loss_streak": 99,
        "tek_stake": 0.05, "k3_stake": 0.05, "sort": "score",
        "mode": "turuncu", "tur_pazar": ("1X2_OU", "1X2_BTTS", "OU_BTTS"),
        "etkin_min": 3.0, "min_edge": 0.06, "max_edge": 0.25,
        "pas_tolerance_days": 30,
    },
    "GOLBANT_V1": {
        "name": "GOLBANT (toplam gol bantları) · turuncu keşif",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: n=26 · getiri −%48,9
        "takim": "turuncu", "model": "TURUNCU-DC",
        "stop_pct": -0.30, "markets": set(), "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 2.0, "max_odds": 30.0, "combo_cap": 1.0,
        "max_daily": 2, "max_open": 6, "max_tek": 2, "loss_streak": 99,
        "tek_stake": 0.05, "k3_stake": 0.05, "sort": "score",
        "mode": "turuncu", "tur_pazar": ("TOTAL_GOALS",),
        "min_edge": 0.08, "max_edge": 0.25, "pas_tolerance_days": 30,
    },
    "HARMAN_V1": {
        "name": "HARMAN (model + piyasa harmanı) · turuncu keşif",
        "retired": True,
        # 🗄 ARŞİV (15.11.2026, kullanıcı kadro kararı): "kalsın dediklerim
        # kalacak, diğerleri arşivle". Silinmedi — geçmişi defterde duruyor,
        # yalnız YENİ BAHİS AÇMIYOR. Gerekçe: n=28 · getiri −%41,6
        "takim": "turuncu", "model": "TURUNCU-DC",
        "stop_pct": -0.30, "markets": set(), "fav_min": 0.0, "min_mp": 0.0,
        "min_odds": 1.40, "max_odds": 15.0, "combo_cap": 1.0,
        "max_daily": 2, "max_open": 6, "max_tek": 2, "loss_streak": 99,
        "tek_stake": 0.05, "k3_stake": 0.05, "sort": "score",
        "mode": "turuncu",
        "tur_pazar": ("1X2", "OU2.5", "BTTS", "1X2_OU", "1X2_BTTS",
                      "OU_BTTS", "TOTAL_GOALS"),
        "harman": 0.5, "min_edge": 0.03, "max_edge": 0.25,
        "pas_tolerance_days": 30,
    },
}

# Bağımsız model rating önbelleği (run_all içinde 1 kez kurulur)
_RATINGS = {"ts": None, "obj": None}


def _get_ratings():
    from datetime import datetime as _dt
    import independent_model as im
    now = _dt.utcnow()
    if _RATINGS["obj"] is not None and _RATINGS["ts"] is not None \
            and (now - _RATINGS["ts"]).total_seconds() < 600:
        return _RATINGS["obj"]
    _RATINGS["obj"] = im.build_current_ratings()
    _RATINGS["ts"] = now
    return _RATINGS["obj"]


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat()


# 🌉 AĞUSTOS'A KÖPRÜ MODU — sezon başlangıcına (10 Ağu aktivasyon) kadar:
#   • tüm ajanlarda stake ×0.5 (off-season gürültüsüne para yakma)
#   • saat bandı zorunlu 12-24 UTC (Asya-sabah −%19.7 / gece −%16.5 kanıtı)
# 2026-08-10'da OTOMATİK kalkar (tarih bazlı — unutma riski yok).
BRIDGE_UNTIL = "2026-08-10"


def bridge_active() -> bool:
    return _now()[:10] < BRIDGE_UNTIL


def ensure_portfolio(pid: str, conn=None) -> None:
    """`conn` verilirse ONU kullanır ve KAPATMAZ.

    ⚠️ start_era bunu kendi açık bağlantısının içinden çağırıyordu; iki ayrı
    yazma bağlantısı SQLite'ta "database is locked" veriyor. Üretim PostgreSQL
    olduğu için canlıda patlamıyordu — yani hata YALNIZ yerel sınamada
    görünüyordu ve bu, ERA geçişinin deploy öncesi denenememesi demekti.
    """
    prof = PROFILES[pid]
    kapat = conn is None
    conn = conn or db.connect()
    try:
        now = _now()
        conn.execute(
            """
            INSERT OR IGNORE INTO paper_portfolio
              (portfolio_id, name, initial_bankroll, current_bankroll,
               peak_bankroll, total_bets, total_wins, total_coupons,
               won_coupons, total_staked, total_return, status,
               strategy_version, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 0, 0, 0, 0, 0, 0, 'active', ?, ?, ?, ?)
            """,
            (pid, prof["name"], INITIAL, INITIAL, INITIAL,
             pid.lower(), f"Agent ligi — {prof['name']}", now, now))
        conn.commit()
        try:
            conn.execute(
                "UPDATE paper_portfolio SET period_start_bankroll=?, "
                "period_start_date=?, period_status='active', "
                "monthly_target_pct=?, stop_loss_pct=?, locked_profit=0, "
                "completed_periods=0 WHERE portfolio_id=? "
                "AND period_start_date IS NULL",
                (INITIAL, now, TARGET_PCT, prof["stop_pct"], pid))
            conn.commit()
        except Exception:
            conn.rollback()
    finally:
        if kapat:
            conn.close()


def _mbs(m: dict) -> int:
    v = m.get("mbs")
    try:
        return int(v) if v else 3
    except Exception:
        return 3


def _loss_streak(conn, pid: str, n: int) -> bool:
    """n ardışık kayıp → PAS. PERMALOCK FIX: mola 48 saat — süre dolunca
    ajan tekrar oynayabilir (eskisi süresiz kilitliyordu: hiç oynamayınca
    son n hep 'lost' kalır → sonsuz PAS)."""
    from datetime import datetime as _dt
    # 🗓 ERA: önceki eranın kayıpları yeni erada mola tetikleyemez
    era = era_start(conn, pid)
    rows = conn.execute(
        "SELECT status, settled_at FROM paper_coupons WHERE portfolio_id=? "
        "AND status IN ('won','lost')" + (" AND created_at >= ?" if era else "")
        + " ORDER BY settled_at DESC LIMIT ?",
        (pid,) + ((era,) if era else ()) + (n,)).fetchall()
    if len(rows) < n or not all(r[0] == "lost" for r in rows):
        return False
    try:
        last = _dt.fromisoformat(str(rows[0][1])[:19])
        return (_dt.utcnow() - last).total_seconds() < 48 * 3600
    except Exception:
        return False


# ════════════════════════════════════════════════════════════════
# 📜 SÖZLEŞME LİGİ — motivasyon: ihtar → kadro dışı → kasa lidere
# ════════════════════════════════════════════════════════════════
# Haftalık değerlendirme (lig saati: PAPER_V1.last_review):
#   A) PERFORMANS: ≥5 karar kuponlular arasında en kötü PnL% (ve <0) → ⚠️ ihtar
#   B) PASİFLİK : son 7 günde 0 kupon kuran saha ajanı → ⚠️ ihtar
#   C) ROTA     : 14. günden sonra PnL% ≤ −10 olan herkes → ⚠️ ihtar
#   2 ihtar → 🚫 KADRO DIŞI: oynayamaz, KALAN KASASI LİG LİDERİNE DEVREDİLİR.
# Yeni ajanlara 5 gün hoşgörü. Her karar journal'a yazılır.

def ensure_contract_columns(conn) -> None:
    for col, typ in (("ihtar_count", "INTEGER"), ("benched", "INTEGER"),
                     ("last_review", "TEXT"), ("era_start", "TEXT"),
                     ("era_no", "INTEGER")):
        # Kolon varsa tabloya DOKUNMAZ (bkz. db.kolon_ekle) — koşulsuz
        # ALTER, paper_portfolio'yu okuyan her şeyi (arayüz dahil) en
        # ağır kilidin arkasında kuyruğa sokuyordu.
        db.kolon_ekle(conn, "paper_portfolio", col, typ)


def _is_benched(conn, pid: str) -> bool:
    try:
        r = conn.execute(
            "SELECT benched FROM paper_portfolio WHERE portfolio_id=?",
            (pid,)).fetchone()
        return bool(r and r[0])
    except Exception:
        # PG: patlayan statement transaction'ı abort eder — rollback ŞART,
        # yoksa aynı bağlantıdaki SONRAKİ tüm sorgular da ölür
        # ("current transaction is aborted"). Canlıdaki sessiz ajan
        # arızasının kök nedeni buydu.
        try:
            conn.rollback()
        except Exception:
            pass
        return False


def _journal(conn, pid: str, title: str, content: str) -> None:
    import uuid
    try:
        conn.execute(
            "INSERT INTO paper_journal (journal_id, portfolio_id, entry_date, "
            "entry_type, title, content, created_at) VALUES (?,?,?,?,?,?,?)",
            (str(uuid.uuid4()), pid, _now()[:10], "LESSON", title, content, _now()))
    except Exception:
        pass


def review_league() -> None:
    """Haftalık sözleşme değerlendirmesi. Lig saati dolmadıysa sessizce çıkar."""
    from datetime import datetime as _dt
    conn = db.connect()
    try:
        ensure_contract_columns(conn)
        clock = conn.execute(
            "SELECT last_review FROM paper_portfolio WHERE portfolio_id='PAPER_V1'"
        ).fetchone()
        clock = clock[0] if clock else None
        now = _dt.utcnow()
        if not clock:
            conn.execute("UPDATE paper_portfolio SET last_review=? "
                         "WHERE portfolio_id='PAPER_V1'", (now.isoformat(),))
            conn.commit()
            print("[LIG] sozlesme saati baslatildi — ilk degerlendirme 7 gun sonra")
            return
        try:
            if (now - _dt.fromisoformat(str(clock)[:19])).days < 7:
                return
        except Exception:
            return

        # 🌉 SEZON ÖNCESİ AF: köprü modunda ihtar DAĞITILMAZ ve mevcut ihtarlar
        # silinir. Gerekçe: köprü bilerek az oynatıyor (stake ×0.5, dar saat
        # bandı) — aynı anda pasiflik/performans cezası kesmek çelişkidir.
        # Gerçek sözleşme baskısı sezonla (10 Ağu sonrası) başlar.
        if bridge_active():
            conn.execute("UPDATE paper_portfolio SET ihtar_count=0 "
                         "WHERE COALESCE(benched,0)=0")
            conn.execute("UPDATE paper_portfolio SET last_review=? "
                         "WHERE portfolio_id='PAPER_V1'", (now.isoformat(),))
            conn.commit()
            print("[LIG] 🌉 sezon öncesi af — ihtarlar sıfırlandı, "
                  "değerlendirme sezona ertelendi")
            return

        from datetime import timedelta as _td
        print("[LIG] 📜 HAFTALIK SOZLESME DEGERLENDIRMESI")
        # KURUCU_V2 (Era-2) de yarışta — lig kuralları ona da işler.
        # 🟠 TURUNCU bu ligin DIŞINDA: kendi ön kayıtlı 60 bahis kuralı var.
        # İçeride olsaydı "lig sonuncusu" ihtarını o alır, asıl sonuncu olan
        # Mavi/Kırmızı ajan kurtulurdu — diğerlerini etkilememe şartı.
        field = [p for p in list(PROFILES) + ["KURUCU_V2"]
                 if not PROFILES.get(p, {}).get("dormant")
                 and not PROFILES.get(p, {}).get("retired")
                 and PROFILES.get(p, {}).get("takim") != "turuncu"
                 and not _is_benched(conn, p)]
        stats = []
        for pid in field:
            row = conn.execute(
                "SELECT current_bankroll, initial_bankroll, created_at, "
                "COALESCE(ihtar_count,0) FROM paper_portfolio "
                "WHERE portfolio_id=?", (pid,)).fetchone()
            if not row:
                continue
            cur, init, created, ihtar = row[0] or 0, row[1] or 1, row[2], row[3]
            try:
                age_d = (now - _dt.fromisoformat(str(created)[:19])).days
            except Exception:
                age_d = 99
            n_dec = conn.execute(
                "SELECT COUNT(*) FROM paper_coupons WHERE portfolio_id=? "
                "AND status IN ('won','lost')", (pid,)).fetchone()[0]
            # ⚠️ P&L CİRODAN HESAPLANIR, KASA ALANLARINDAN DEĞİL.
            # Eski hâli (cur-init)/init idi ve kadro dışı bırakma işlemi HER İKİ
            # alanı da değiştiriyor: devredilen kasa benched ajanın
            # initial_bankroll'undan düşülüp lidere ekleniyor. Payda bozulunca
            # yüzde anlamsızlaşıyor ve kasa eksiye düşebiliyor.
            # Ölçüldü (24.10.2026) — defterdeki yüzde vs gerçek ciro:
            #   EUVOX  yatan 4.200 → dönen 4.432 = +%5,5 (+232 TL KÂRDA)
            #          ama defter −%100 diyordu ve "lig sonuncusu" sayılıp atıldı
            #   AVCI   kasa −229 TL · ÇARPAN −1.500 TL  (kâğıt kasa eksiye düşemez)
            # Ciro oranı devirden ETKİLENMEZ: ne yatırdın, ne geri geldi.
            tr = conn.execute(
                "SELECT COALESCE(SUM(stake),0), COALESCE(SUM(actual_return),0) "
                "FROM paper_coupons WHERE portfolio_id=? AND status!='open'",
                (pid,)).fetchone()
            yatan, donen = float(tr[0] or 0), float(tr[1] or 0)
            pnl_pct = ((donen - yatan) / yatan * 100) if yatan > 0 else 0.0
            from datetime import timedelta as _td
            # Hipotez ajanlarına (HOCA/SIMYACI/ERKENKUS) geniş pasiflik
            # penceresi: PAS onların meşru davranışı (pas_tolerance_days).
            tol = PROFILES.get(pid, {}).get("pas_tolerance_days", 7)
            n_win = conn.execute(
                "SELECT COUNT(*) FROM paper_coupons WHERE portfolio_id=? "
                "AND created_at > ?",
                (pid, (now - _td(days=tol)).isoformat())).fetchone()[0]
            stats.append({"pid": pid, "cur": cur, "init": init,
                          "pnl_pct": pnl_pct, "yatan": yatan,
                          "age": age_d, "n_dec": n_dec, "n_win": n_win,
                          "tol": tol, "ihtar": ihtar})

        new_ihtar: dict[str, list] = {}
        # ── KONTROL ÇİZGİSİ ────────────────────────────────────────────
        # ⚠️ "Lig sonuncusu" ve "≤ -%10" eşikleri SKILL ÖLÇMÜYOR.
        # Ölçüldü: iddaa marjı tek bahiste %10-13, kombinede ayak başına
        # bileşik. Yani kenarı olmayan HER ajan yapısal olarak -%10'un
        # altına iner; "rota" kuralı ulaşılamaz bir çıtaydı. "Lig sonuncusu"
        # ise her değerlendirmede MUTLAKA birini bulur — en iyi ajan bile
        # tek başına kalsa sonuncu olur. İkisi birlikte ligi kendiliğinden
        # boşaltan bir cırcır: 24.10.2026'da Mavi'nin çalışan 5 ajanının
        # tamamı bu yolla kadro dışı kaldı (EUVOX +232 TL KÂRDAYKEN).
        #
        # Doğru soru "eksi mi?" değil, "RASTGELE SEÇİMDEN kötü mü?".
        # JOKER tam bu iş için var. Yoksa marj tabanına düşülür.
        MARJ_TABAN = -13.0
        joker = next((s for s in stats if s["pid"] == "JOKER_V1"
                      and s["n_dec"] >= 20), None)
        kontrol = joker["pnl_pct"] if joker else MARJ_TABAN
        # Kontrolden bu kadar kötü olmak gerçek bir fark sayılır (ölçüm
        # gürültüsü tek bahiste ±%5 mertebesinde).
        FARK = 10.0

        # A) performans: kontrolden BELİRGİN kötü (n_dec>=5)
        perf = [s for s in stats if s["n_dec"] >= 5 and s["age"] >= 5
                and s["pnl_pct"] < kontrol - FARK]
        if perf:
            worst = min(perf, key=lambda s: s["pnl_pct"])
            new_ihtar.setdefault(worst["pid"], []).append(
                f"performans ({worst['pnl_pct']:+.1f}% ciro — kontrol "
                f"{kontrol:+.1f}%, fark {worst['pnl_pct'] - kontrol:+.1f}p)")
        # B) pasiflik — 🩺 ÖLÇÜM ŞARTI: ceza YALNIZCA teşhis "oynayabilirdin"
        # dediğinde. Sessizliğin nedeni teknik tıkanıklık (🔴), meşru PAS (⚪),
        # limit/dönem/uyku ise ajan suçlu değildir; sistem suçludur.
        # (2026-08 dersi: scipy çöküşü 9 ajanı haksız kadro dışı bıraktı.)
        try:
            conn.execute("CREATE TABLE IF NOT EXISTS agent_diag "
                         "(ts TEXT, pid TEXT, status TEXT, detail TEXT)")
            drows = conn.execute(
                "SELECT pid, status FROM agent_diag WHERE ts > ?",
                ((now - _td(days=7)).isoformat(),)).fetchall()
        except Exception:
            conn.rollback()
            drows = []
        could_play = {r[0] for r in drows if "OYNAYAB" in (r[1] or "")}
        diag_seen = {r[0] for r in drows}
        for s in stats:
            if s["age"] >= s["tol"] and s["n_win"] == 0:
                if diag_seen and s["pid"] not in could_play:
                    print(f"[LIG] 🩺 {s['pid']} pasiflik ihtarı DÜŞTÜ — "
                          f"teşhis: oynayabileceği pozisyon yoktu")
                    continue
                new_ihtar.setdefault(s["pid"], []).append(
                    f"pasiflik ({s['tol']} günde 0 kupon)")
        # C) rota: 14+ gün VE kontrolden belirgin kötü VE ölçülebilir hacim.
        # Eski eşik (-%10) marj tabanının üstündeydi; kenarsız her ajan oraya
        # düşer, yani kural skill değil YAŞ ölçüyordu — en eski ajan önce gider.
        for s in stats:
            if s["age"] >= 14 and s["n_dec"] >= 20 \
                    and s["pnl_pct"] < kontrol - FARK:
                new_ihtar.setdefault(s["pid"], []).append(
                    f"rota ({s['pnl_pct']:+.1f}% ciro, kontrol {kontrol:+.1f}%)")

        leader = max(stats, key=lambda s: s["pnl_pct"]) if stats else None
        for pid, reasons in new_ihtar.items():
            s = next(x for x in stats if x["pid"] == pid)
            total = s["ihtar"] + 1          # değerlendirme başına max +1 ihtar
            reason_txt = "; ".join(reasons)
            if total >= 2 and leader and leader["pid"] != pid:
                # 🚫 KADRO DIŞI + kasa devri (initial üzerinden — recompute uyumlu)
                devir = max(0.0, s["cur"])
                conn.execute(
                    "UPDATE paper_portfolio SET benched=1, ihtar_count=?, "
                    "updated_at=? WHERE portfolio_id=?",
                    (total, now.isoformat(), pid))
                conn.execute(
                    "UPDATE paper_portfolio SET initial_bankroll="
                    "initial_bankroll - ?, updated_at=? WHERE portfolio_id=?",
                    (devir, now.isoformat(), pid))
                conn.execute(
                    "UPDATE paper_portfolio SET initial_bankroll="
                    "initial_bankroll + ?, updated_at=? WHERE portfolio_id=?",
                    (devir, now.isoformat(), leader["pid"]))
                _journal(conn, pid, "🚫 KADRO DIŞI",
                         f"2. ihtar ({reason_txt}). Kalan kasa "
                         f"{devir:.0f} TL lig lideri {leader['pid']}'e devredildi.")
                _journal(conn, leader["pid"], "💰 KASA DEVRİ",
                         f"Kadro dışı {pid}'den {devir:.0f} TL devraldı (lig lideri).")
                print(f"[LIG] 🚫 {pid} KADRO DISI ({reason_txt}) -> "
                      f"{devir:.0f} TL {leader['pid']}'e")
            else:
                conn.execute(
                    "UPDATE paper_portfolio SET ihtar_count=?, updated_at=? "
                    "WHERE portfolio_id=?", (total, now.isoformat(), pid))
                _journal(conn, pid, f"⚠️ İHTAR {total}/2",
                         f"Sözleşme ihlali: {reason_txt}. Bir ihtar daha = "
                         f"kadro dışı + kasa lidere devir.")
                print(f"[LIG] ⚠️ {pid} ihtar {total}/2 ({reason_txt})")

        conn.execute("UPDATE paper_portfolio SET last_review=? "
                     "WHERE portfolio_id='PAPER_V1'", (now.isoformat(),))
        conn.commit()
        # Devir sonrası sayaçları senkronla
        try:
            from recompute_portfolio import recompute
            for s in stats:
                recompute(s["pid"], verbose=False)
        except Exception:
            pass
    finally:
        conn.close()


# ════════════════════════════════════════════════════════════════
# 🔥 POPÜLER aday kaynağı — yazar pick'leri + konsensüs + sharp
# ════════════════════════════════════════════════════════════════

def _vig_strip(odds_list):
    inv = [1.0 / o for o in odds_list if o and o > 1.0]
    if len(inv) != len(odds_list) or not inv:
        return None
    t = sum(inv)
    return [x / t for x in inv]


def _popular_candidates(prof: dict, tag: str) -> list[dict]:
    from datetime import datetime as _dt, timedelta as _td
    import json as _json

    # 1) Taze ingest (2 saatte bir; iddaa contentv2 — Railway'den erişilebilir)
    try:
        scr = str(THIS_DIR / "scrapers")
        if scr not in sys.path:
            sys.path.insert(0, scr)
        conn = db.connect()
        conn.execute(
            "CREATE TABLE IF NOT EXISTS tipster_picks ("
            "tipster_id TEXT, tipster_name TEXT, source TEXT, posted_at TEXT, "
            "kickoff_iso TEXT, home_team TEXT, away_team TEXT, market TEXT, "
            "selection TEXT, pick_odd REAL, stake_units REAL, confidence REAL, "
            "settled INTEGER, won INTEGER, inserted_at TEXT, raw_json TEXT)")
        conn.commit()
        last = conn.execute(
            "SELECT MAX(inserted_at) FROM tipster_picks").fetchone()[0]
        conn.close()
        stale = True
        if last:
            try:
                stale = (_dt.utcnow() - _dt.fromisoformat(str(last)[:19])) > _td(hours=2)
            except Exception:
                stale = True
        if stale:
            from iddaa_tipster_scraper import ingest_all_editors
            res = ingest_all_editors(delay=0.3)
            print(f"{tag} yazar taramasi: {res}")
    except Exception as e:
        print(f"{tag} yazar taramasi atlandi: {str(e)[:70]}")

    # 2) Bekleyen pick'ler + yazar kalitesi (Wilson alt sınırı)
    now19 = _now()[:19]
    conn = db.connect()
    try:
        pend = [dict(r) for r in conn.execute(
            "SELECT tipster_id, tipster_name, market, selection, pick_odd, "
            "kickoff_iso, raw_json, inserted_at FROM tipster_picks "
            "WHERE settled=0").fetchall()]
        qual_rows = conn.execute(
            "SELECT tipster_id, SUM(won), COUNT(*) FROM tipster_picks "
            "WHERE settled=1 GROUP BY tipster_id").fetchall()
    finally:
        conn.close()
    try:
        from iddaa_tipster_scraper import wilson_interval
    except Exception:
        def wilson_interval(w, n, z=1.96):
            return ((w / n) if n else 0.0, 1.0)
    quality = {}
    n_mature = 0
    for tid, w, n in qual_rows:
        w, n = int(w or 0), int(n or 0)
        quality[tid] = wilson_interval(w, n)[0] if n >= 10 else 0.42
        if n >= 10:
            n_mature += 1
    mature = n_mature >= 3   # ≥3 yazarın gerçek track-record'u oluşana dek KORUMA

    # 3) Pazar eşleme + eventId ile matches_v2 join + konsensüs gruplama
    def _map(mkt, sel):
        s = (sel or "").strip()
        if mkt == "1X2" and s in ("1", "X", "2", "0"):
            return ("1X2", "X" if s in ("X", "0") else s)
        if mkt in ("OU2.5", "OU2,5"):
            if "st" in s.lower():          # Üst/Ust
                return ("UST_25", "UST")
            if "lt" in s.lower():          # Alt
                return ("ALT_25", "ALT")
        if mkt == "BTTS":
            if s.lower().startswith("var"):
                return ("KG_VAR", "VAR")
            if s.lower().startswith("yok"):
                return ("KG_YOK", "YOK")
        return None

    ODDS_COL = {("1X2", "1"): "closing_1", ("1X2", "X"): "closing_X",
                ("1X2", "2"): "closing_2", ("UST_25", "UST"): "closing_over25",
                ("ALT_25", "ALT"): "closing_under25",
                ("KG_VAR", "VAR"): "closing_btts_yes",
                ("KG_YOK", "YOK"): "closing_btts_no"}

    groups: dict = {}
    for p in pend:
        ko = str(p.get("kickoff_iso") or "")[:19]
        if not ko or ko <= now19:
            continue
        mapped = _map(p.get("market"), p.get("selection"))
        if not mapped:
            continue
        try:
            raw = _json.loads(p.get("raw_json") or "{}")
        except Exception:
            raw = {}
        eid = raw.get("eventId")
        if not eid:
            continue
        key = (str(eid),) + mapped
        g = groups.setdefault(key, {"editors": set(), "sharp": [], "q": []})
        g["editors"].add(p.get("tipster_id"))
        g["q"].append(quality.get(p.get("tipster_id"), 0.42))
        odd, cur = raw.get("odd"), raw.get("currentOdd")
        if odd and cur:
            g["sharp"].append(1.0 if float(cur) < float(odd) else 0.0)

    conn = db.connect()
    picks: list[dict] = []
    try:
        for (eid, mkt, sel), g in groups.items():
            m = conn.execute(
                "SELECT * FROM matches_v2 WHERE external_id_iddaa=? "
                "AND is_settled=0 AND kickoff_utc > ?",
                (eid, now19)).fetchone()
            if m is None:
                continue
            m = dict(m)
            odds = m.get(ODDS_COL[(mkt, sel)]) or m.get(ODDS_COL[(mkt, sel)].lower())
            try:
                odds = float(odds)
            except (TypeError, ValueError):
                continue
            if odds < prof["min_odds"]:
                continue
            # vig'siz olasılık (dürüst model_prob)
            if mkt == "1X2":
                probs = _vig_strip([m.get("closing_1"), m.get("closing_X"),
                                    m.get("closing_2")])
                mp = probs[{"1": 0, "X": 1, "2": 2}[sel]] if probs else None
            elif mkt in ("UST_25", "ALT_25"):
                probs = _vig_strip([m.get("closing_over25"), m.get("closing_under25")])
                mp = probs[0 if mkt == "UST_25" else 1] if probs else None
            else:
                probs = _vig_strip([m.get("closing_btts_yes"), m.get("closing_btts_no")])
                mp = probs[0 if mkt == "KG_VAR" else 1] if probs else None
            if mp is None:
                mp = 1.0 / odds
            n_ed = len(g["editors"])
            best_q = max(g["q"]) if g["q"] else 0.42
            sharp = (sum(g["sharp"]) / len(g["sharp"])) if g["sharp"] else 0.0
            # 🌉 köprü: Avrupa saat bandı herkese
            if bridge_active():
                try:
                    if not (12 <= int(str(m.get("kickoff_utc"))[11:13]) < 24):
                        continue
                except Exception:
                    continue
            # KORUMA: karne olgunlaşmadan yalnız SHARP-teyitli pick oyna
            if not mature and sharp < 0.5:
                continue
            score = 0.45 * best_q + 0.30 * sharp + 0.25 * (1.0 if n_ed >= 2 else 0.4)
            if score < prof.get("pop_min_score", 0.45):
                continue
            picks.append({
                "market": mkt, "pick": sel, "odds": odds,
                "implied_prob": 1.0 / odds, "model_prob": mp,
                "edge": mp - 1.0 / odds,
                "signal_name": f"POP_{n_ed}Y" + ("_SHARP" if sharp >= 0.5 else ""),
                "signal_score": round(score, 3), "_match": m,
            })
    finally:
        conn.close()
    print(f"{tag} popüler aday: {len(groups)} grup -> {len(picks)} kural-geçen pick")
    return picks


def _midband_candidates(prof: dict, tag: str, matches: list[dict]) -> list[dict]:
    """🦁 CESUR aday kaynağı: 2-yollu pazarlarda 1.60-2.00 bandındaki tarafı
    vig'siz olasılığıyla değerlendir, maç başına EN OLASI adayı al. Sinyal
    motoru bu bandda yapısal olarak sessiz (eşikleri düşük-oran için) —
    bu yüzden kendi kaynağı var."""
    picks: list[dict] = []
    # v1.2: maça min_lead_h saatten az kalan maç aday DEĞİL — geç giriş üç
    # dönemde de fiyatın altında kaldı (ajan_karne.py, 17.09.2026).
    from datetime import datetime as _dtm
    _min_lead = float(prof.get("min_lead_h") or 0)
    _simdi = _dtm.utcnow()
    _gec = 0
    for m in matches:
        if _min_lead:
            try:
                _ko = _dtm.fromisoformat(
                    str(m.get("kickoff_utc") or "").replace("Z", "")[:19])
            except ValueError:
                continue
            if (_ko - _simdi).total_seconds() / 3600.0 < _min_lead:
                _gec += 1
                continue
        opts = []
        for pair, legs in (
            (("closing_over25", "closing_under25"),
             (("UST_25", "UST"), ("ALT_25", "ALT"))),
            (("closing_btts_yes", "closing_btts_no"),
             (("KG_VAR", "VAR"), ("KG_YOK", "YOK"))),
        ):
            try:
                o_a = float(m.get(pair[0]) or m.get(pair[0].lower()) or 0)
                o_b = float(m.get(pair[1]) or m.get(pair[1].lower()) or 0)
            except (TypeError, ValueError):
                continue
            probs = _vig_strip([o_a, o_b])
            if not probs:
                continue
            for (mkt, pick), o, mp in ((legs[0], o_a, probs[0]),
                                       (legs[1], o_b, probs[1])):
                if mkt == "KG_VAR":
                    continue          # kanıt yasağı CESUR'da da geçerli
                if mkt not in prof.get("markets", {mkt}):
                    continue          # v1.1: profil pazar seti (ALT atıldı)
                if prof["min_odds"] <= o <= prof.get("max_odds", 99) \
                        and mp >= prof["min_mp"]:
                    opts.append((mkt, pick, o, mp))
        if not opts:
            continue
        mkt, pick, o, mp = max(opts, key=lambda x: x[3])
        picks.append({
            "market": mkt, "pick": pick, "odds": o,
            "implied_prob": 1.0 / o, "model_prob": mp,
            "edge": mp - 1.0 / o, "signal_name": "MIDBAND",
            "signal_score": mp, "_match": m,
        })
    print(f"{tag} 🦁 orta-band aday: {len(picks)}"
          + (f" · {_gec} maç elendi (maça <{_min_lead:.0f} sa)" if _gec else ""))
    return picks


def _fade_candidates(prof: dict, tag: str) -> list[dict]:
    """🪞 TERS: iddaa yazarlarının BEKLEYEN 2-yollu pick'lerinin KARŞI tarafı.
    Aynı maçta yazarlar iki zıt taraftaysa çelişki → maç atlanır."""
    from datetime import datetime as _dt, timedelta as _td
    import json as _json
    # Yazar taraması taze mi (POPULER uykuda olsa da tersleme akışı canlı kalır)
    try:
        scr = str(THIS_DIR / "scrapers")
        if scr not in sys.path:
            sys.path.insert(0, scr)
        conn = db.connect()
        last = conn.execute("SELECT MAX(inserted_at) FROM tipster_picks").fetchone()[0]
        conn.close()
        stale = True
        if last:
            try:
                stale = (_dt.utcnow() - _dt.fromisoformat(str(last)[:19])) > _td(hours=2)
            except Exception:
                pass
        if stale:
            from iddaa_tipster_scraper import ingest_all_editors
            ingest_all_editors(delay=0.3)
    except Exception as e:
        print(f"{tag} yazar taramasi atlandi: {str(e)[:60]}")

    OPP = {("OU2.5", "u"): ("ALT_25", "ALT", "closing_under25"),
           ("OU2.5", "a"): ("UST_25", "UST", "closing_over25"),
           ("BTTS", "v"):  ("KG_YOK", "YOK", "closing_btts_no"),
           ("BTTS", "y"):  ("KG_VAR", "VAR", "closing_btts_yes")}
    now19 = _now()[:19]
    conn = db.connect()
    try:
        pend = [dict(r) for r in conn.execute(
            "SELECT market, selection, raw_json, kickoff_iso, tipster_id "
            "FROM tipster_picks WHERE settled=0").fetchall()]
        groups: dict = {}
        for pck in pend:
            ko = str(pck.get("kickoff_iso") or "")[:19]
            if not ko or ko <= now19:
                continue
            mkt = pck.get("market"); sel = (pck.get("selection") or "").lower()
            if mkt in ("OU2.5", "OU2,5"):
                side = "u" if ("st" in sel) else ("a" if "lt" in sel else None)
                key0 = ("OU2.5", side)
            elif mkt == "BTTS":
                side = "v" if sel.startswith("var") else ("y" if sel.startswith("yok") else None)
                key0 = ("BTTS", side)
            else:
                continue
            if not side or key0 not in OPP:
                continue
            try:
                eid = _json.loads(pck.get("raw_json") or "{}").get("eventId")
            except Exception:
                eid = None
            if not eid:
                continue
            g = groups.setdefault((str(eid), key0[0]), {})
            g.setdefault(side, set()).add(pck.get("tipster_id"))
        picks: list[dict] = []
        for (eid, fam), sides in groups.items():
            if len(sides) > 1:
                continue                      # yazarlar çelişiyor → atla
            side = next(iter(sides))
            n_y = len(sides[side])
            omkt, opick, ocol = OPP[(fam, side)]
            m = conn.execute(
                "SELECT * FROM matches_v2 WHERE external_id_iddaa=? "
                "AND is_settled=0 AND kickoff_utc > ?", (eid, now19)).fetchone()
            if m is None:
                continue
            m = dict(m)
            o = m.get(ocol) or m.get(ocol.lower())
            try:
                o = float(o)
            except (TypeError, ValueError):
                continue
            if not (prof["min_odds"] <= o <= prof.get("max_odds", 99)):
                continue
            pair = {"ALT_25": ("closing_over25", "closing_under25", 1),
                    "UST_25": ("closing_over25", "closing_under25", 0),
                    "KG_YOK": ("closing_btts_yes", "closing_btts_no", 1),
                    "KG_VAR": ("closing_btts_yes", "closing_btts_no", 0)}[omkt]
            probs = _vig_strip([m.get(pair[0]), m.get(pair[1])])
            mp = probs[pair[2]] if probs else 1.0 / o
            picks.append({
                "market": omkt, "pick": opick, "odds": o,
                "implied_prob": 1.0 / o, "model_prob": mp,
                "edge": mp - 1.0 / o,
                "signal_name": f"TERS_{n_y}Y", "signal_score": float(n_y),
                "_match": m,
            })
        print(f"{tag} 🪞 yazar-ters aday: {len(groups)} pick grubu -> {len(picks)}")
        return picks
    finally:
        conn.close()


def _joker_candidates(prof: dict, tag: str, matches: list[dict]) -> list[dict]:
    """🃏 Deterministik-rastgele kontrol seçimi: maç kimliğinden hash ile
    pazar seç (tekrarlanabilir — Date.now/random yok). Şans çizgisi üretir."""
    picks: list[dict] = []
    for m in matches:
        opts = []
        for mkt, pick, col in (("1X2", "1", "closing_1"), ("1X2", "2", "closing_2"),
                               ("UST_25", "UST", "closing_over25"),
                               ("ALT_25", "ALT", "closing_under25"),
                               ("KG_VAR", "VAR", "closing_btts_yes"),
                               ("KG_YOK", "YOK", "closing_btts_no")):
            o = m.get(col) or m.get(col.lower())
            try:
                o = float(o)
            except (TypeError, ValueError):
                continue
            if prof["min_odds"] <= o <= prof.get("max_odds", 99):
                opts.append((mkt, pick, o))
        if not opts:
            continue
        h = (int(m.get("match_id") or 0) * 2654435761) % (2 ** 32)
        mkt, pick, o = opts[h % len(opts)]
        picks.append({
            "market": mkt, "pick": pick, "odds": o,
            "implied_prob": 1.0 / o, "model_prob": 1.0 / o,
            "edge": 0.0, "signal_name": "JOKER",
            "signal_score": (h % 1000) / 1000.0, "_match": m,
        })
    print(f"{tag} 🃏 rastgele aday: {len(picks)}")
    return picks


def _engine_candidates(prof: dict, tag: str, matches: list[dict],
                       eng: PaperEngine) -> list[dict]:
    """Sinyal-motoru aday aşaması (profil filtreleriyle). build_coupons ve
    🏛 KONSEY oylaması aynı fonksiyonu kullanır."""
    mode = prof.get("mode")
    # Model modu (HOCA/SIMYACI): bağımsız Poisson gol modelini yükle
    ratings = None
    im = None
    if mode in ("confirm", "value"):
        # ⚠️ TEMBEL IMPORT: independent_model ağır bağımlılık taşır. Koşulsuz
        # import edilirse (eski hâli) motor ailesinin TAMAMI runtime'da
        # ModuleNotFoundError ile düşer — 2026-08 tıkanıklığının kök nedeni.
        try:
            ratings = _get_ratings()
            import independent_model as im  # noqa: F401 (sadece model modunda)
        except Exception as e:
            print(f"{tag} model yuklenemedi ({e}) -> PAS")
            return []
    _probs_cache: dict = {}

    picks: list[dict] = []
    lgs = prof.get("leagues")
    for m in matches:
        # 🏟 Lig-scope (TRIVOX=T1, EUVOX=Avrupa): yalnız kendi ligleri
        if lgs and (m.get("league_code") not in lgs):
            continue
        # ⏰ Zaman filtreleri (ERKENKUŞ): erken-giriş penceresi + saat bandı
        kh_eff = prof.get("kick_hours")   # saat kısıtı yalnız profil bazlı (30g veri global yasağı desteklemedi)
        if prof.get("min_lead_h") or kh_eff or prof.get("lead_forbid"):
            from datetime import datetime as _dt
            ko = str(m.get("kickoff_utc") or "")[:19]
            try:
                lead_h = (_dt.fromisoformat(ko) - _dt.utcnow()).total_seconds() / 3600
                ko_hour = int(ko[11:13])
            except Exception:
                continue
            if prof.get("min_lead_h") and lead_h < prof["min_lead_h"]:
                continue
            lf = prof.get("lead_forbid")
            if lf and lf[0] <= lead_h < lf[1]:   # 🧤 ölüm penceresi (6-40sa)
                continue
            if kh_eff and not (kh_eff[0] <= ko_hour < kh_eff[1]):
                continue
        try:
            sigs = eng.evaluate_match(m)
        except Exception:
            continue
        for s in sigs:
            s["_match"] = m
            mkt = s.get("market") or ""
            mp = s.get("model_prob") or 0
            if mkt == "KG_VAR":                    # tüm ajanlarda yasak (kanıt)
                continue
            if mkt == "1X2":
                if mp < prof["fav_min"]:
                    continue
            elif mkt not in prof["markets"]:
                continue
            if mp < prof["min_mp"] or (s.get("odds") or 0) < prof["min_odds"]:
                continue
            if prof.get("max_odds") and (s.get("odds") or 0) > prof["max_odds"]:
                continue
            # ── MODEL FİLTRESİ (HOCA=çift-onay · SIMYACI=değer) ──
            if ratings is not None:
                mid = m.get("match_id")
                if mid not in _probs_cache:
                    try:
                        _probs_cache[mid] = ratings.predict(m)
                    except Exception:
                        _probs_cache[mid] = None
                ip = im.model_prob_for(_probs_cache[mid], mkt, s.get("pick"))
                if ip is None:                      # ikinci görüş yoksa oynamaz
                    continue
                dev = ip - mp
                s["_dev"] = dev
                if mode == "confirm" and abs(dev) > prof["confirm_max_dev"]:
                    continue
                if mode == "value" and dev < prof["value_min_edge"]:
                    continue
            picks.append(s)

    return picks


# ════════════════════════════════════════════════════════════════
# 🏛 KONSEY — iç-Polymarket: ajan heyeti oylaması
# ════════════════════════════════════════════════════════════════
# Oy hakkı olan aileler (JOKER=şans, POPULER=uykuda, sezon ajanları hariç):
COUNCIL_VOTERS = {
    "TEMKINLI_V1": "motor", "MEMUR_V1": "motor", "AVCI_V1": "motor",
    "ERKENKUS_V1": "motor", "KALECI_V1": "motor",
    "HOCA_V1": "model", "SIMYACI_V1": "model",
    "CESUR_V1": "band", "TERS_V1": "fade",
}


def _multiplier_candidates(prof: dict, tag: str) -> list[dict]:
    """🎰 ÇARPAN: market_odds'tan korelasyon-değerli kombine seçimler.
    matches_v2'yi ve sinyal motorunu HİÇ kullanmaz (izolasyon şartı)."""
    try:
        import multiplier_agent as ma
    except Exception as e:
        print(f"{tag} çarpan modülü yüklenemedi: {e}")
        return []
    mk = prof.get("combo_market", "1X2_OU")
    try:
        if mk in getattr(ma, "MODEL_MARKETS", set()):
            # ⚽ model-fiyatlı pazar (BANT · DEVRE)
            cs = ma.model_candidates(
                market=mk, min_edge=prof.get("min_edge", 0.10),
                min_odds=prof.get("min_odds", 2.0),
                max_odds=prof.get("max_odds", 40.0))
        else:
            cs = ma.candidates(
                combo_market=mk,
                min_edge=prof.get("min_edge", ma.MIN_EDGE),
                min_odds=prof.get("min_odds", ma.MIN_ODDS),
                max_odds=prof.get("max_odds", ma.MAX_ODDS),
                residual_gate=prof.get("residual_gate", True))
    except Exception as e:
        print(f"{tag} aday üretilemedi: {e}")
        return []
    if not cs:
        print(f"{tag} {prof.get('combo_market','1X2_OU')}: korelasyon-değerli "
              f"kombine yok (pazar defteri bekleniyor)")
        return []
    conn = db.connect()
    try:
        mm = {}
        # DİKKAT: fetch_iddaa_live event id'yi external_id_iddaa'ya yazıyor
        # (iddaa_event_id kolonu boş kalıyor) — ikisini de dene.
        for r in conn.execute(
                "SELECT match_id, external_id_iddaa, iddaa_event_id FROM matches_v2 "
                "WHERE is_settled=0 AND (external_id_iddaa IS NOT NULL "
                "OR iddaa_event_id IS NOT NULL)").fetchall():
            for k in (r[1], r[2]):
                if k:
                    mm[str(k)] = r[0]
    except Exception:
        conn.rollback()
        mm = {}
    finally:
        conn.close()
    picks = []
    for c in cs:
        mid = mm.get(str(c["event_id"]))
        if not mid:
            continue                      # eşleşmeyen maç oynanmaz
        # paper_engine.place_coupons TÜM bu alanları bekler — eksikse
        # kupon kurulur ama YERLEŞTİRME aşamasında KeyError ile düşer.
        mp = 1.0 / c["fair"] if c.get("fair") else 0.0
        ip = 1.0 / c["odds"] if c.get("odds") else 0.0
        picks.append({
            "market": c["market"], "pick": c["pick"], "odds": c["odds"],
            "model_prob": mp, "implied_prob": ip, "edge": mp - ip,
            "signal_score": c["edge"] / 100.0,
            "signal_name": "KORELASYON_DEGERI",
            "_strength": c.get("strength_label"),
            "_match": {"match_id": mid, "home_team": c["home"],
                       "away_team": c["away"], "league_code": c["league"],
                       "kickoff_utc": c["kickoff"], "mbs": 1},
        })
    print(f"{tag} 🔴 {len(picks)} korelasyon-değerli kombine "
          f"({prof.get('combo_market','1X2_OU')}, edge ≥ "
          f"%{prof.get('min_edge', 0.08)*100:.0f})")
    return picks


def _council_candidates(prof: dict, tag: str, matches: list[dict],
                        eng: PaperEngine) -> list[dict]:
    """Her seçmen ajanın filtrelerini aynı maç havuzuna uygula, oyları
    SERVET-AĞIRLIKLI topla (Polymarket mantığı: kasası büyüyenin sözü ağır),
    quorum (≥3 seçmen) + aile-çeşitliliği (≥2 kaynak ailesi — yankı odası
    engeli) sağlayan pick'ler KURUL KARARI olur."""
    conn = db.connect()
    banks = {r[0]: (r[1] or 1000.0) for r in conn.execute(
        "SELECT portfolio_id, current_bankroll FROM paper_portfolio").fetchall()}
    conn.close()
    votes: dict = {}
    for vpid, fam in COUNCIL_VOTERS.items():
        vprof = PROFILES.get(vpid)
        if not vprof or vprof.get("dormant"):
            continue
        vtag = f"[KURUL·{vpid.split('_')[0]}]"
        try:
            if vprof.get("mode") == "midband":
                vp = _midband_candidates(vprof, vtag, matches)
            else:
                vp = _engine_candidates(vprof, vtag, matches, eng)
        except Exception:
            continue
        w = max(0.25, min(2.0, banks.get(vpid, 1000.0) / 1000.0))
        for x in vp:
            key = (x["_match"].get("match_id"), x["market"], x["pick"])
            v = votes.setdefault(key, {"w": 0.0, "voters": set(),
                                       "fams": set(), "s": x})
            v["w"] += w
            v["voters"].add(vpid)
            v["fams"].add(fam)
    picks: list[dict] = []
    for key, v in votes.items():
        if len(v["voters"]) >= prof.get("quorum", 3)                 and len(v["fams"]) >= prof.get("min_families", 2):
            x = dict(v["s"])
            x["signal_name"] = f"KURUL_{len(v['voters'])}oy"
            x["signal_score"] = round(v["w"], 2)
            picks.append(x)
    print(f"{tag} 🏛 oylama: {len(votes)} aday pick -> {len(picks)} kurul kararı "
          f"(quorum≥{prof.get('quorum',3)}, aile≥{prof.get('min_families',2)}, "
          f"servet-ağırlıklı)")
    return picks


def _sort_key(prof: dict):
    mode = prof["sort"]
    if mode == "hunt":
        return lambda s: (1 if "SHARP" in (s.get("signal_name") or "") else 0,
                          s.get("edge") or -9, s.get("odds") or 0)
    if mode == "score":
        return lambda s: (s.get("signal_score") or 0, s.get("model_prob") or 0)
    if mode == "value":
        return lambda s: (s.get("_dev") or -9, s.get("odds") or 0)
    if mode == "pop":
        return lambda s: (s.get("signal_score") or 0, s.get("odds") or 0)
    return lambda s: (s.get("model_prob") or 0, s.get("signal_score") or 0)


# ════════════════════════════════════════════════════════════════
# 🎫 LİSANS SİSTEMİ — SABİT BIDDING (prop-firm modeli)
# ────────────────────────────────────────────────────────────────
# İlke (finansal matematik): SEÇİM becerisi (alpha) ile BOYUTLANDIRMA
# (sizing) asla aynı metrikte karışmaz. Herkes SABİT 100 TL/kupon oynar →
# ROI/karşılaştırma stake politikasından arınır. Kanıtlanmış beceri
# (flat-LCB = ortalama birim-kâr − 1σ/√n şans cezası) daha büyük sabit
# stake İZNİ kazandırır; terfide kasa tahsisi initial_bankroll'a eklenir
# (kâr sayılmaz — recompute ile tutarlı). Beceri bozulursa stake izni
# otomatik 100'e döner (tahsis edilen kasa kalır).
LICENSE_TIERS = [
    # (isim, sabit stake, kasa tabanı, min karar kuponu, min flat-LCB)
    ("🥇 EFSANE", 1000.0, 10000.0, 60, 0.05),
    ("🥈 USTA",    500.0,  5000.0, 30, 0.00),
    ("🎫 ÇAYLAK",  100.0,     0.0,  0, None),
]


def era_start(conn, pid: str):
    """Yürürlükteki eranın başlangıcı (yoksa None → tüm tarih)."""
    try:
        r = conn.execute("SELECT era_start FROM paper_portfolio WHERE portfolio_id=?",
                         (pid,)).fetchone()
        return r[0] if r and r[0] else None
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        return None


def flat_skill(conn, pid: str, era: str | None = "auto"):
    """Karar kuponlarından stake-bağımsız beceri: (n, ortalama birim-kâr, LCB).
    Her kupon 1 birim sabit stake ile yeniden hesaplanır: won → oran−1, lost → −1.
    Varsayılan olarak YALNIZ yürürlükteki era ölçülür (era=None → tüm tarih)."""
    if era == "auto":
        era = era_start(conn, pid)
    rows = conn.execute(
        "SELECT status, combined_odds FROM paper_coupons "
        "WHERE portfolio_id=? AND status IN ('won','lost')"
        + (" AND created_at >= ?" if era else ""),
        (pid,) + ((era,) if era else ())).fetchall()
    fp = [((r[1] or 1) - 1) if r[0] == 'won' else -1.0 for r in rows]
    n = len(fp)
    if not n:
        return 0, None, None
    mean = sum(fp) / n
    if n < 5:
        return n, mean, None
    std = (sum((x - mean) ** 2 for x in fp) / n) ** 0.5
    return n, mean, mean - std / (n ** 0.5)


def license_for(conn, pid: str):
    """Ajanın GÜNCEL lisansı: (isim, sabit stake, kasa tabanı)."""
    n, _mean, lcb = flat_skill(conn, pid)
    for name, unit, floor, min_n, min_lcb in LICENSE_TIERS:
        if min_lcb is None:
            return name, unit, floor
        if n >= min_n and lcb is not None and lcb > min_lcb:
            return name, unit, floor
    return LICENSE_TIERS[-1][:3]


def manage_licenses():
    """Terfi kontrolü: hak eden ajana kalıcı lisans kaydı + kasa tahsisi."""
    conn = db.connect()
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS agent_license "
                     "(pid TEXT PRIMARY KEY, tier TEXT, unit REAL, granted_ts TEXT)")
        for pid in list(PROFILES.keys()) + ["KURUCU_V2"]:
            tier, unit, floor = license_for(conn, pid)
            row = conn.execute(
                "SELECT unit FROM agent_license WHERE pid=?", (pid,)).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO agent_license (pid, tier, unit, granted_ts) "
                    "VALUES (?,?,?,?)", (pid, tier, unit, _now()))
                continue
            if unit > (row[0] or 100.0):
                delta = 0.0
                pr = conn.execute(
                    "SELECT initial_bankroll FROM paper_portfolio "
                    "WHERE portfolio_id=?", (pid,)).fetchone()
                if pr:
                    delta = max(0.0, floor - (pr[0] or 0.0))
                    if delta > 0:
                        conn.execute(
                            "UPDATE paper_portfolio SET "
                            "initial_bankroll=initial_bankroll+?, "
                            "current_bankroll=current_bankroll+? "
                            "WHERE portfolio_id=?", (delta, delta, pid))
                conn.execute(
                    "UPDATE agent_license SET tier=?, unit=?, granted_ts=? "
                    "WHERE pid=?", (tier, unit, _now(), pid))
                print(f"[LISANS] 🎉 {pid}: {tier} terfisi — "
                      f"sabit stake {unit:.0f} TL, kasa tahsisi +{delta:.0f} TL")
        conn.commit()
    finally:
        conn.close()


def build_coupons(pid: str, eng: PaperEngine) -> list[dict]:
    prof = PROFILES[pid]
    tag = f"[{pid.split('_')[0]}]"
    if prof.get("retired"):
        print(f"{tag} 🏁 EMEKLI (kanit yok) -> oynamaz")
        return []
    if prof.get("dormant"):
        print(f"{tag} 😴 sezon bekliyor (Agustos'ta aktive edilecek) -> PAS")
        return []
    conn = db.connect()
    if _is_benched(conn, pid):
        conn.close()
        print(f"{tag} 🚫 KADRO DISI (sozlesme feshedildi) -> oynayamaz")
        return []
    try:
        if _loss_streak(conn, pid, prof["loss_streak"]):
            print(f"{tag} {prof['loss_streak']} ardisik kayip -> PAS")
            return []
        today = _now()[:10]
        # 🗓 ERA: önceki eranın kuponları yeni eranın günlük/açık limitini yemez
        _era = era_start(conn, pid)
        _ec = " AND created_at >= ?" if _era else ""
        _ep = (_era,) if _era else ()
        n_today = conn.execute(
            "SELECT COUNT(*) FROM paper_coupons WHERE portfolio_id=? "
            "AND session_date=?" + _ec, (pid, today) + _ep).fetchone()[0]
        n_open = conn.execute(
            "SELECT COUNT(*) FROM paper_coupons WHERE portfolio_id=? "
            "AND status='open'" + _ec, (pid,) + _ep).fetchone()[0]
        if n_today >= prof["max_daily"] or n_open >= prof["max_open"]:
            print(f"{tag} limit (bugun {n_today}/{prof['max_daily']}, "
                  f"acik {n_open}/{prof['max_open']}) -> PAS")
            return []
        # ⚠️ KALAN HAK (19.09): kontrol yalnız "limit doldu mu" diye bakıyor,
        # montaj ise her koşuda max_daily kadar kupon kurabiliyordu. Günde
        # birkaç koşu olduğu için limit SIZIYORDU (ölçüldü: 01.08'den beri 17
        # ajan-gün — CARPAN 17.09'da 3/2, AVCI ve CESUR 07.09'da 6/3). Montaja
        # yalnız KALAN hak verilir — TÜM takımlarda aynı kural (kullanıcı:
        # "standartlaştırmak lazım"). Mavi'nin hacmi limit yükseltilerek
        # açıldı (günde 10), sızıntıyla değil.
        _kalan = min(prof["max_daily"] - n_today, prof["max_open"] - n_open)
        prof = {**prof, "max_daily": _kalan,
                "max_tek": min(prof.get("max_tek", _kalan), _kalan)}
        rows = conn.execute(
            """
            SELECT * FROM matches_v2
            WHERE is_settled=0 AND kickoff_utc > ? AND closing_1 IS NOT NULL
              AND match_id NOT IN (
                  SELECT pb.match_id FROM paper_bets pb
                  JOIN paper_coupons pc ON pb.coupon_id=pc.coupon_id
                  WHERE pc.status='open' AND pc.portfolio_id=?
                    AND pb.match_id IS NOT NULL)
            ORDER BY kickoff_utc ASC LIMIT 200
            """, (_now(), pid)).fetchall()
        matches = [dict(r) for r in rows]
        # 🔒 ÇİFT BAHİS KİLİDİ: bu portföyün ZATEN açık pozisyonu olan maçlar.
        # Motor modları bunu matches sorgusunda alıyordu; fade/popular kendi
        # aday kaynağını kullandığı için filtreyi ATLIYORDU → aynı bahis
        # günlerce tekrar kuruluyordu (TERS 3x, POPÜLER 2x — karneyi şişirdi).
        open_matches = set()
        open_keys = set()
        try:
            for r in conn.execute(
                    "SELECT pb.match_id, pb.market, pb.pick FROM paper_bets pb "
                    "JOIN paper_coupons pc ON pb.coupon_id=pc.coupon_id "
                    "WHERE pc.portfolio_id=? AND pc.status='open'", (pid,)).fetchall():
                open_matches.add(r[0])
                open_keys.add((r[0], r[1], r[2]))
        except Exception:
            conn.rollback()
    finally:
        conn.close()

    per = eng.manage_period(pid)
    if not per["can_bet"]:
        print(f"{tag} donem kilidi ({per['status']}) -> PAS")
        return []
    bankroll = per["period_start_bankroll"]

    # 🎫 SABİT BIDDING: stake = lisans birimi (varsayılan 100 TL)
    try:
        conn_l = db.connect()
        _tier, unit, _fl = license_for(conn_l, pid)
        conn_l.close()
    except Exception:
        unit = 100.0

    mode = prof.get("mode")
    # 🎰 ÇARPAN modu: izole kombine pazarı (market_odds)
    if mode == "multiplier":
        picks = _multiplier_candidates(prof, tag)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        picks.sort(key=lambda x: -(x.get("signal_score") or 0))
        return _assemble_coupons(prof, bankroll, picks, unit)

    # 🏛 KONSEY modu: ajan heyeti oylaması (iç-Polymarket)
    if mode == "council":
        picks = _council_candidates(prof, tag, matches, eng)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        picks.sort(key=_sort_key(prof), reverse=True)
        return _assemble_coupons(prof, bankroll, picks, unit)

    # 🟠 TURUNCU modu: bağımsız skor modeli (turuncu_agent) — izole hat.
    # Hata burada YAKALANMAZ: run_profile bu ajanı 🔴 TIKANIKLIK yazar,
    # diğer ajanlar etkilenmez (fail-loud ilkesi).
    # 🟢 TOTO modu: haftanın Toto maçlarını iddaa'da oynar. Montaj diğer
    # takımlarla AYNI (_assemble_coupons) — kullanıcı şartı: "aynı diğer
    # takımlar gibi oynasın".
    # 🟡🟢 PAZAR modu: SARI (Çifte Şans) ve YEŞİL (ucuz A/Ü çizgisi).
    # Montaj diğer takımlarla AYNI — ayrı bir kupon mantığı yok.
    # 🎯 MASTER modu: başka ajanların seçimlerinden hedef orana montaj.
    # _assemble_coupons KULLANMAZ — o pick'ten kupon kurar, bu ise
    # zaten hazır kuponlar üretir.
    if mode == "master":
        kup = _master_kuponlari(prof, tag, unit)
        return kup[:max(0, prof["max_daily"])]

    # 🔫 SWAT modu: ilk yarı pazarları, izole veri hattı (12_SWAT).
    if mode == "swat":
        picks = _swat_adaylari(prof, tag)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        picks.sort(key=_sort_key(prof), reverse=True)
        return _assemble_coupons(prof, bankroll, picks, unit)

    if mode == "pazar":
        picks = _pazar_adaylari(prof, tag)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        picks.sort(key=_sort_key(prof), reverse=True)
        return _assemble_coupons(prof, bankroll, picks, unit)

    if mode == "toto":
        picks = _toto_adaylari(prof, tag)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        picks.sort(key=_sort_key(prof), reverse=True)
        return _assemble_coupons(prof, bankroll, picks, unit)

    # ⚫ SİSTEM modu: ayakları diğer takımların görüşünden alır, C(n,k)
    # kupon kurar. Montaj _assemble_coupons DEĞİL — o tek/ikili/üçlü mantığı
    # kurar, sistem ise tek bir seçim kümesinin altkümeleridir.
    if mode == "sistem":
        picks = _sistem_adaylari(prof, tag, matches, eng)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        kup = _sistem_kuponlari(prof, picks, unit)
        if not kup:
            print(f"{tag} ⚪ MEŞRU PAS sistem için yeterli ayak yok "
                  f"({len(picks)} aday, {prof.get('sistem_n', 5)} gerek)")
        return kup[:max(0, prof["max_daily"])]

    if mode == "turuncu":
        import turuncu_agent as _ta
        picks = _ta.adaylar(prof, tag)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        return _assemble_coupons(prof, bankroll, picks, unit)

    # 🦁 CESUR modu: orta-band (1.60-2.00) kendi aday kaynağı
    if mode == "midband":
        picks = _midband_candidates(prof, tag, matches)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        picks.sort(key=_sort_key(prof), reverse=True)
        return _assemble_coupons(prof, bankroll, picks, unit)

    # 🪞 TERS modu: yazar pick'lerinin karşı tarafı
    if mode == "fade":
        picks = _fade_candidates(prof, tag)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        picks.sort(key=_sort_key(prof), reverse=True)
        return _assemble_coupons(prof, bankroll, picks, unit)

    # 🃏 JOKER modu: kontrol ajanı — rastgele seçim, sinyal motoru yok
    if mode == "joker":
        picks = _joker_candidates(prof, tag, matches)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        picks.sort(key=_sort_key(prof), reverse=True)
        return _assemble_coupons(prof, bankroll, picks, unit)

    # 🔥 POPÜLER modu: aday kaynağı sinyal motoru DEĞİL — yazar+konsensüs
    if mode == "popular":
        picks = _popular_candidates(prof, tag)
        picks = _lock_open(picks, open_matches, open_keys, tag)
        picks.sort(key=_sort_key(prof), reverse=True)
        return _assemble_coupons(prof, bankroll, picks, unit)

    picks = _engine_candidates(prof, tag, matches, eng)
    picks = _lock_open(picks, open_matches, open_keys, tag)
    picks.sort(key=_sort_key(prof), reverse=True)
    return _assemble_coupons(prof, bankroll, picks, unit)


def _lock_open(picks: list[dict], open_matches: set, open_keys: set,
               tag: str = "") -> list[dict]:
    """🔒 Açık pozisyonu olan maça İKİNCİ kez girme (mod fark etmez)."""
    out = []
    for p in picks:
        m = p.get("_match") or {}
        mid = m.get("match_id")
        if mid in open_matches or (mid, p.get("market"), p.get("pick")) in open_keys:
            continue
        out.append(p)
    if tag and len(out) != len(picks):
        print(f"{tag} 🔒 {len(picks)-len(out)} aday elendi (zaten açık pozisyon)")
    return out


# ─────────────────────────────────────────────────────────────
# 🟡🟢 PAZAR DEFTERİ MODU — SARI ve YEŞİL takım aday üreteci
# ─────────────────────────────────────────────────────────────
# Fiyat kaynağı matches_v2'nin 7 kapanış sütunu DEĞİL, `market_odds`
# (pazar defteri). Orada 20 pazar × 4.688 maç var ve bugüne dek yalnız
# ÇARPAN ajanı okuyordu. Toplama zaten çalışıyordu (market_book.capture,
# fetch_iddaa_live'dan çağrılıyor); eksik olan tek şey okuyan ajandı.
#
# ⚠️ YALNIZ SONUÇLANABİLEN PAZAR: defterde İlk Yarı 1X2 (3.635 maç),
# İY/MS (1.041) ve handikap fiyatları da var ama buraya KONMADI. İY
# pazarları ilk yarı skoru olmadan sonuçlanamaz (matches_v2'de %0) ve
# sonucu belli olmayan bahis ajanı ölçülemez kılar. Handikap ise ölçülen
# en pahalı pazar (%22,4 marj; 1X2 %16,8).
_PAZAR_ESLEME = {
    "DC": {"1 ve 0": ("CIFTE_SANS", "1X"), "1 ve 2": ("CIFTE_SANS", "12"),
           "0 ve 2": ("CIFTE_SANS", "X2")},
    "OU1.5": {"Alt": ("ALT_UST", "ALT 1.5"), "Üst": ("ALT_UST", "ÜST 1.5")},
    "OU3.5": {"Alt": ("ALT_UST", "ALT 3.5"), "Üst": ("ALT_UST", "ÜST 3.5")},
}
# Çifte Şans'ın üç seçimi birbirini DIŞLAMAZ (her biri 3 sonucun 2'sini
# kapsar), olasılıkları 2,0'a toplanır. 1,0'a normalize etmek marjı %134
# gösterirdi — ölçümde tam bu çıktı ve hata sanılabilirdi.
_PAZAR_TOPLAM = {"DC": 2.0}


def _poisson_ust(lam: float, k: int) -> float:
    """P(X >= k), X ~ Poisson(lam) — toplam gol dağılımı için."""
    import math
    if lam <= 0:
        return 0.0
    alt = 0.0
    for i in range(k):
        alt += math.exp(-lam) * lam ** i / math.factorial(i)
    return max(0.0, min(1.0, 1.0 - alt))


def _lambda_coz(p_ust25: float):
    """2.5 çizgisinin marjsız olasılığından toplam gol beklentisi.

    P(X >= 3) = p ise lam'ı ikiye bölme ile bul. Tek parametreli Poisson
    gerçek gol dağılımını TAM vermez (hafif aşırı yayılım var); bu yüzden
    buradan çıkan sapma "kenar" SAYILAMAZ, yalnız aday sıralama ölçütüdür.
    Gerçek sınav YEŞİL JOKER'dir: kural model hatasından ibaretse rastgele
    kontrolü geçemez.
    """
    if not (0.01 < p_ust25 < 0.99):
        return None
    a, b = 0.05, 8.0
    for _ in range(60):
        o = (a + b) / 2.0
        if _poisson_ust(o, 3) < p_ust25:
            a = o
        else:
            b = o
    return (a + b) / 2.0


def _pazar_adaylari(prof: dict, tag: str) -> list[dict]:
    """market_odds (pazar defteri) üzerinden aday üret — SARI ve YEŞİL."""
    import random as _rnd
    from datetime import datetime as _dt, timezone as _tz
    kod = prof["pazar_kod"]
    esle = _PAZAR_ESLEME.get(kod)
    if not esle:
        print(f"{tag} 🔴 TIKANIKLIK bilinmeyen pazar kodu: {kod}")
        return []
    bacak = set(prof.get("pazar_bacak") or esle.keys())
    simdi = _dt.now(_tz.utc).isoformat()
    conn = db.connect()
    try:
        r = conn.execute(
            "SELECT mo.iddaa_event_id, mo.selection, mo.odd "
            "FROM market_odds mo JOIN matches_v2 mv "
            "  ON CAST(mv.external_id_iddaa AS TEXT) "
            "   = CAST(mo.iddaa_event_id AS TEXT) "
            "WHERE mo.market = ? AND mo.odd > 1.01 "
            "  AND COALESCE(mv.is_settled,0) = 0 AND mv.kickoff_utc > ? "
            "ORDER BY mo.ts", (kod, simdi)).fetchall()
        if not r:
            print(f"{tag} ⚪ MEŞRU PAS pazar defterinde {kod} için "
                  f"başlamamış maç yok")
            return []
        # ts'e göre sıralı okundu: sonraki yazım öncekini ezer → EN SON fiyat
        son: dict = {}
        for ev, sec, odd in r:
            son.setdefault(str(ev), {})[str(sec)] = float(odd)
        # ⚠️ YALNIZ fiyatı olan maçlar çekilir. İlk yazımda bütün
        # başlamamış maçlar (112 sütun × binlerce satır) her ajan için
        # yeniden okunuyordu — beş ajan, beş tam tarama. Pazar defterinde
        # fiyatı olmayan maçın burada zaten işi yok.
        ids = list(son.keys())
        maclar = {}
        for i in range(0, len(ids), 400):          # SQLite parametre sınırı
            parca = ids[i:i + 400]
            q = ("SELECT * FROM matches_v2 WHERE COALESCE(is_settled,0)=0 "
                 "AND kickoff_utc > ? AND CAST(external_id_iddaa AS TEXT) IN ("
                 + ",".join("?" * len(parca)) + ")")
            for mr in conn.execute(q, tuple([simdi] + parca)).fetchall():
                m = dict(mr)
                maclar[str(m.get("external_id_iddaa"))] = m
    finally:
        conn.close()

    picks, eksik = [], 0
    for ev, secimler in son.items():
        m = maclar.get(ev)
        if not m:
            eksik += 1
            continue
        tam = _PAZAR_TOPLAM.get(kod, 1.0)
        toplam = sum(1.0 / o for o in secimler.values())
        if toplam <= 0:
            continue
        aday = []
        for sec, o in secimler.items():
            if sec not in bacak or sec not in esle:
                continue
            if not (prof["min_odds"] <= o <= prof.get("max_odds", 99)):
                continue
            mkt, pick = esle[sec]
            aday.append({"market": mkt, "pick": pick, "odds": o,
                         "model_prob": (1.0 / o) / toplam * tam,
                         "sec": sec})
        if not aday:
            continue
        sec_ = None
        if prof.get("pazar_rastgele"):
            sec_ = _rnd.choice(aday)
            sec_["skor"], sec_["ad"] = 0.0, "RASTGELE"
        elif kod == "DC":
            # ARİTMETİK: Çifte Şans mı, aynı maçın 1X2 ikilisi mi ucuz?
            try:
                o1 = float(m.get("closing_1") or 0)
                ox = float(m.get("closing_X") or 0)
                o2 = float(m.get("closing_2") or 0)
            except (TypeError, ValueError):
                continue
            if min(o1, ox, o2) <= 1.01:
                continue
            ikili = {"1 ve 0": (o1, ox), "1 ve 2": (o1, o2),
                     "0 ve 2": (ox, o2)}
            for a in aday:
                p = ikili.get(a["sec"])
                if not p:
                    continue
                sentetik = 1.0 / (1.0 / p[0] + 1.0 / p[1])
                a["skor"], a["ad"] = (a["odds"] - sentetik) / sentetik, "DC-SENTETIK"
                if a["skor"] >= float(prof.get("pazar_min_fark", 0.0)) and (
                        sec_ is None or a["skor"] > sec_["skor"]):
                    sec_ = a
        else:
            # ÇİZGİ: aynı maçın 2.5 çizgisinden ima edilen Poisson dağılımı
            # bu çizgide ne diyor?
            try:
                ou = float(m.get("closing_over25") or 0)
                uu = float(m.get("closing_under25") or 0)
            except (TypeError, ValueError):
                continue
            if min(ou, uu) <= 1.01:
                continue
            lam = _lambda_coz((1.0 / ou) / (1.0 / ou + 1.0 / uu))
            if lam is None:
                continue
            k = 2 if kod == "OU1.5" else 4   # Üst 1.5 → X>=2 · Üst 3.5 → X>=4
            p_ust = _poisson_ust(lam, k)
            for a in aday:
                bek = p_ust if a["sec"] == "Üst" else (1.0 - p_ust)
                a["skor"], a["ad"] = bek - a["model_prob"], "CIZGI-POISSON"
                if a["skor"] > 0 and (sec_ is None or a["skor"] > sec_["skor"]):
                    sec_ = a
        if not sec_:
            continue
        picks.append({
            "market": sec_["market"], "pick": sec_["pick"],
            "odds": sec_["odds"], "implied_prob": 1.0 / sec_["odds"],
            "model_prob": sec_["model_prob"], "edge": sec_["skor"],
            "signal_name": sec_["ad"], "signal_score": sec_["skor"],
            "_match": m,
        })
    print(f"{tag} 🟡 pazar defteri ({kod}) aday: {len(picks)}"
          + (f" · {eksik} maç matches_v2'de yok" if eksik else ""))
    return picks


# ─────────────────────────────────────────────────────────────
# 🔫 SWAT MODU — İLK YARI pazarları, izole veri hattından
# ─────────────────────────────────────────────────────────────
# Fiyat: market_odds (pazar defteri, iddaa).
# İlk yarı skoru: 12_SWAT/swat_mac — AYRI tablo, matches_v2'ye yazılmaz.
#
# ⚠️ İKİ KAPI, ikisi de kapalıyken ajan HİÇ oynamaz:
#   1) Maç swat_mac'te olmalı → yani kapsadığımız bir lig-sezonda.
#      Lig koduna GÜVENİLMİYOR (matches_v2.league_code %94 'ALL'/boş);
#      SWAT'ın evreni "çektiğimiz lig-sezonun fikstürü" olarak tanımlı.
#   2) O ligin ilk yarı DOLULUĞU ölçülmüş ve eşiği geçmiş olmalı.
#      Sağlayıcının "bu ligi kapsıyoruz" demesi yetmez — kapsam bir şema
#      iddiasıdır, veri iddiası değil.
# Veri yoksa aday yok, bahis yok, sahte ölçüm yok.
_SWAT_ESLEME = {
    "HT_OU0.5": {"Alt": ("IY_ALT_UST", "ALT 0.5"),
                 "Üst": ("IY_ALT_UST", "ÜST 0.5")},
    "HT_OU1.5": {"Alt": ("IY_ALT_UST", "ALT 1.5"),
                 "Üst": ("IY_ALT_UST", "ÜST 1.5")},
    "HT_1X2": {"1": ("IY_1X2", "1"), "0": ("IY_1X2", "0"),
               "2": ("IY_1X2", "2")},
}


def _swat_kapi(conn):
    """(kapsanan mac_id kümesi, oynanabilir lig kümesi) — ikisi de gerekli."""
    try:
        import sys as _s
        from pathlib import Path as _P
        _d = str(_P(__file__).resolve().parent.parent / "12_SWAT")
        if _d not in _s.path:
            _s.path.insert(0, _d)
        import swat_db as _sw
    except Exception:
        return {}, set()
    try:
        ligler = _sw.oynanabilir_ligler(conn)
        if not ligler:
            return {}, set()
        q = ",".join("?" * len(ligler))
        r = conn.execute(
            f"SELECT mac_id, lig FROM swat_mac WHERE lig IN ({q})",
            tuple(ligler)).fetchall()
        return {str(a): str(b) for a, b in r}, ligler
    except Exception:
        return {}, set()


def _swat_adaylari(prof: dict, tag: str) -> list[dict]:
    """İlk yarı pazarlarından aday üret — SWAT."""
    import random as _rnd
    from datetime import datetime as _dt, timezone as _tz
    pazarlar = tuple(prof.get("swat_pazar") or ())
    taraf = str(prof.get("swat_taraf") or "rastgele")
    if not pazarlar:
        print(f"{tag} 🔴 TIKANIKLIK swat_pazar tanımsız")
        return []
    simdi = _dt.now(_tz.utc).isoformat()
    conn = db.connect()
    try:
        kapsam, ligler = _swat_kapi(conn)
        if not kapsam:
            print(f"{tag} ⚪ MEŞRU PAS ilk yarı verisi olan lig yok — "
                  f"SWAT veri hattı henüz dolmamış (12_SWAT)")
            return []
        q = ",".join("?" * len(pazarlar))
        r = conn.execute(
            "SELECT mo.iddaa_event_id, mo.market, mo.selection, mo.odd "
            "FROM market_odds mo JOIN matches_v2 mv "
            "  ON CAST(mv.external_id_iddaa AS TEXT) "
            "   = CAST(mo.iddaa_event_id AS TEXT) "
            f"WHERE mo.market IN ({q}) AND mo.odd > 1.01 "
            "  AND COALESCE(mv.is_settled,0) = 0 AND mv.kickoff_utc > ? "
            "ORDER BY mo.ts", tuple(pazarlar) + (simdi,)).fetchall()
        if not r:
            print(f"{tag} ⚪ MEŞRU PAS pazar defterinde açık ilk yarı "
                  f"fiyatı yok")
            return []
        son = {}
        for ev, mkt, sec, odd in r:
            son.setdefault((str(ev), str(mkt)), {})[str(sec)] = float(odd)
        ids = sorted({a for a, _ in son})
        maclar = {}
        for i in range(0, len(ids), 400):
            parca = ids[i:i + 400]
            qq = ("SELECT * FROM matches_v2 WHERE COALESCE(is_settled,0)=0 "
                  "AND CAST(external_id_iddaa AS TEXT) IN ("
                  + ",".join("?" * len(parca)) + ")")
            for mr in conn.execute(qq, tuple(parca)).fetchall():
                m = dict(mr)
                maclar[str(m.get("external_id_iddaa"))] = m
    finally:
        conn.close()

    picks, kapsam_disi = [], 0
    for (ev, mkt), secimler in son.items():
        m = maclar.get(ev)
        if not m:
            continue
        if str(m.get("match_id")) not in kapsam:
            kapsam_disi += 1
            continue
        esle = _SWAT_ESLEME.get(mkt) or {}
        toplam = sum(1.0 / o for o in secimler.values())
        if toplam <= 0:
            continue
        aday = []
        for sec, o in secimler.items():
            if sec not in esle:
                continue
            if not (prof["min_odds"] <= o <= prof.get("max_odds", 99)):
                continue
            mk, pk = esle[sec]
            aday.append({"market": mk, "pick": pk, "odds": o,
                         "model_prob": (1.0 / o) / toplam})
        if len(aday) < 2:
            continue      # tek taraflı fiyat marjsızlaştırılamaz
        if taraf == "kisa":
            s_ = min(aday, key=lambda x: x["odds"])
        elif taraf == "uzun":
            s_ = max(aday, key=lambda x: x["odds"])
        else:
            s_ = _rnd.choice(aday)
        picks.append({
            "market": s_["market"], "pick": s_["pick"], "odds": s_["odds"],
            "implied_prob": 1.0 / s_["odds"], "model_prob": s_["model_prob"],
            # Kenar iddiası YOK — bu ölçüm ajanı. 0 yazmak dürüst olanı;
            # uydurma bir kenar yazmak sıralamayı da karneyi de bozardı.
            "edge": 0.0, "signal_name": f"SWAT-{taraf.upper()}",
            "signal_score": s_["model_prob"], "_match": m,
        })
    print(f"{tag} 🔫 SWAT ({'+'.join(pazarlar)}) aday: {len(picks)}"
          + (f" · {kapsam_disi} maç kapsam dışı" if kapsam_disi else "")
          + f" · oynanabilir lig: {len(ligler)}")
    return picks


def _toto_adaylari(prof: dict, tag: str) -> list[dict]:
    """🟢 TOTO TAKIM adayları: haftanın Toto maçları, iddaa fiyatıyla.

    Toto tarafı AYRI bir üründür (09_TOTO, kendi tabloları). Buradan YALNIZ
    OKURUZ: son analizi alır, iddaa eşleşmesi olan maçlarda kenarı hesaplar.
    Toto'nun hiçbir tablosuna yazılmaz — iki ürünün birbirini etkilememesi
    şartı korunur.

    event_id → match_id: paper_bets match_id ister, yoksa bahis SONUÇLANAMAZ.
    Eşleşmeyen maç aday OLMAZ (ölçüldü: 8/8 eşleşiyor, ama milli haftalarda
    Toto maçlarının yarısı iddaa programında hiç yok).
    """
    import os
    import sys as _sys
    _t = os.path.join(os.path.dirname(THIS_DIR), "09_TOTO")
    if _t not in _sys.path:
        _sys.path.append(_t)              # SONA: ad çakışmasında BetAgents kazanır
    try:
        import toto_db
        import toto_iddaa as TI
    except Exception as e:
        print(f"{tag} 🔴 TOTO modülü yüklenemedi: {type(e).__name__}: {e}")
        return []
    try:
        A = toto_db.son_analiz()
    except Exception as e:
        print(f"{tag} 🔴 Toto analizi okunamadı: {type(e).__name__}: {e}")
        return []
    if not A:
        print(f"{tag} ⚪ MEŞRU PAS Toto analizi yok (hafta açılmamış olabilir)")
        return []

    # Hedef seçimi artık üretecin kendi içinde: "isabet" en olası sonucu,
    # "getiri" beklentisi en yüksek sonucu, "rastgele" kontrolü verir. Maç
    # başına EN ÇOK BİR seçim orada garanti ediliyor; burada tekrar süzmeye
    # gerek yok (eskiden kontrol dalı bunu elle yapıyordu ve iki ayrı yerde
    # aynı kural iki farklı şekilde yazılıydı).
    hedef = prof.get("toto_hedef", "isabet")
    ham = TI.adaylar(A, hedef=hedef,
                     min_kenar=float(prof.get("toto_min_kenar", 0.02)),
                     min_oran=prof["min_odds"],
                     max_oran=prof.get("max_odds", 6.0))
    if not ham:
        print(f"{tag} ⚪ MEŞRU PAS Toto maçlarında eşiği geçen kenar yok")
        return []

    conn = db.connect()
    try:
        picks, kayip = [], 0
        for x in ham:
            r = conn.execute(
                "SELECT * FROM matches_v2 WHERE external_id_iddaa = ?",
                (str(x["event_id"]),)).fetchone()
            if not r:
                kayip += 1
                continue
            m = dict(r)
            picks.append({**x, "_match": m})
    finally:
        conn.close()
    print(f"{tag} 🟢 TOTO aday: {len(picks)}"
          + (f" · {kayip} maç matches_v2'de yok" if kayip else ""))
    return picks


def _sistem_adaylari(prof: dict, tag: str, matches: list[dict], eng) -> list[dict]:
    """SİSTEM ajanının ayak havuzu.

    Rastgele kontrol dışındakiler sinyal motorunun adaylarını kullanır —
    yani SİSTEM takımı kendi görüşünü üretmez, DİĞER takımların görüşünü
    kaldıraçlar. Kasıtlı: böylece ölçülen şey "sistem şekli ne katıyor"
    olur, araya yeni bir seçim becerisi karışmaz.
    """
    if prof.get("rastgele"):
        return _joker_candidates(prof, tag, matches)
    return _engine_candidates(prof, tag, matches, eng)


def _master_kuponlari(prof: dict, tag: str, unit: float) -> list[dict]:
    """KUPON MASTER: başka ajanların açık pozisyonlarından kupon kur.

    ⚠️ ÇALIŞMA SIRASI: adaylar açık paper_bets'ten okunur, yani bu ajan
    diğerlerinden SONRA koşarsa bugünün seçimlerini görür, önce koşarsa
    dünkü açık pozisyonları görür. İkisi de geçerli — açık bahis,
    sonuçlanmamış gelecek maç demektir. Sıraya bağımlılık YOK.
    """
    import kupon_master as KM
    conn = db.connect()
    try:
        karne = KM.KO.karne_haritasi(conn)
        aday = KM.KO.gunun_adaylari(conn)
        # ⚠️ Ölçülen bant tablosu olmadan şans fiyattan türer ve şişer.
        import kalibrasyon as _KB
        bant = _KB.bant_tablosu(conn)
    finally:
        conn.close()
    # Kendi takımının kuponlarını tekrar monte etme
    aday = [a for a in aday
            if PROFILES.get(a.get("ajan"), {}).get("takim") != "kupon"]
    # ⚠️ Sınırlar PROFİLDEN. Verilmezse kupon_master'ın kendi
    # varsayılanları koşar (dar) — yani mevcut davranış değişmez.
    kup = KM.uret(aday, karne, en_cok=prof["max_daily"],
                  rastgele=bool(prof.get("master_rastgele")),
                  bant_tablosu=bant,
                  maks_ayak=prof.get("master_maks_ayak"),
                  **(prof.get("master_sinirlar") or {}))
    if not kup:
        print(f"{tag} ⚪ MEŞRU PAS hedef orana ({KM.HEDEF_ORAN:.2f}) oturan "
              f"kombinasyon yok ({len(aday)} aday)")
        return []
    conn = db.connect()
    try:
        maclar = {}
        for mr in conn.execute(
                "SELECT * FROM matches_v2 WHERE is_settled=0").fetchall():
            m = dict(mr)
            maclar[str(m.get("match_id"))] = m
    finally:
        conn.close()
    out = []
    for x in kup:
        picks = []
        for a in x["ayaklar"]:
            m = maclar.get(str(a.get("mac_id")))
            if not m:
                break
            picks.append({
                "market": a["market"], "pick": a["pick"],
                "odds": float(a["oran"]),
                "implied_prob": 1.0 / float(a["oran"]),
                "model_prob": a["_p"]["ajan"],
                "edge": a["_p"]["ajan"] - a["_p"]["piyasa"],
                "signal_name": f"MONTAJ<{str(a.get('ajan')).split('_')[0]}>",
                "signal_score": a["_p"]["ajan"], "_match": m})
        if len(picks) != x["ayak"]:
            continue
        out.append({
            "coupon_type": f"M{x['ayak']}@{x['oran']:.2f}",
            "picks": picks, "stake": unit,
            "combined_odds": round(x["oran"], 3),
            "potential_return": round(unit * x["oran"], 2)})
    kpi = sum(1 for x in kup if x["kpi"])
    print(f"{tag} 🎯 montaj: {len(out)} kupon · KPI geçen {kpi} · "
          f"aday {len(aday)}")
    return out


def _sistem_kuponlari(prof: dict, picks: list[dict], unit: float = 100.0) -> list[dict]:
    """n ayak seç, C(n,k) kombinasyonunu ayrı kupon olarak döndür.

    Her maçtan EN ÇOK BİR ayak: aynı maçın iki sonucu hem korelasyonlu hem de
    çoğu zaman birbirini dışlar; sistemin bağımsızlık varsayımı çöker ve
    P(≥k) hesabı yalan söyler.
    """
    import itertools
    n = int(prof.get("sistem_n", 5))
    k = int(prof.get("sistem_k", 4))
    gorulen, secim = set(), []
    for p in sorted(picks, key=lambda x: -(x.get("signal_score") or 0)):
        mid = (p.get("_match") or {}).get("match_id")
        if mid in gorulen:
            continue
        gorulen.add(mid)
        secim.append(p)
        if len(secim) == n:
            break
    if len(secim) < n:
        return []
    out = []
    for c in itertools.combinations(secim, k):
        co = 1.0
        for x in c:
            co *= float(x["odds"])
        out.append({
            "coupon_type": f"S_{k}/{n}", "picks": list(c), "stake": unit,
            "combined_odds": round(co, 3),
            "potential_return": round(unit * co, 2)})
    return out


def _assemble_coupons(prof: dict, bankroll: float, picks: list[dict],
                      unit: float = 100.0) -> list[dict]:
    """Aday pick'lerden MBS-uyumlu kupon montajı (TEK öncelik + tavanlı K3).
    Hem sinyal-motorlu ajanlar hem 🔥 POPÜLER aynı montajı kullanır.
    🎫 SABİT BIDDING: her kupon lisans birimi kadar (varsayılan 100 TL) —
    beceri ölçümü stake politikasından arınır; % stake tarihe karıştı."""
    coupons: list[dict] = []
    used: set = set()
    slots = prof["max_daily"]

    # ⏱ GERÇEKLİK KURALI (filtre değil, oynanabilirlik): maça 30 dakikadan
    # az kalan ayak kupona giremez. Gerekçe: iddaa maç başlarken kapatır;
    # kâğıt üstünde "kazanan" bir kupon gerçekte hiç oynanamamış olurdu →
    # ölçüm yalan söyler. (Ölçüldü: 154 kuponun 3'ü <60 dk, biri +3 dk.)
    from datetime import datetime as _dtl, timedelta as _tdl
    _floor = (_dtl.utcnow() + _tdl(minutes=30)).isoformat()
    _before = len(picks)
    picks = [x for x in picks
             if str((x.get("_match") or {}).get("kickoff_utc") or "") > _floor]
    if _before != len(picks):
        print(f"    ⏱ {_before - len(picks)} aday elendi (maça <30 dk)")

    # 1) TEK'ler (MBS=1) — kanıt: 1-2 ayak ezici üstün
    n_tek = 0
    for s in picks:
        if len(coupons) >= slots or n_tek >= prof["max_tek"]:
            break
        m = s["_match"]
        if _mbs(m) != 1 or m.get("match_id") in used:
            continue
        stake = round(unit, 2)
        coupons.append({
            "coupon_type": "A_TEK", "picks": [s], "stake": stake,
            "combined_odds": round(s["odds"], 3),
            "potential_return": round(stake * s["odds"], 2)})
        used.add(m.get("match_id"))
        n_tek += 1

    # 1.5) K2 (MBS<=2 çiftler) — arşiv hücresi: 2-ayak 7/7 kazanç +43.9%
    if len(coupons) < slots:
        pair = []
        for x in picks:
            mid = x["_match"].get("match_id")
            if mid in used or any(p["_match"].get("match_id") == mid for p in pair):
                continue
            if _mbs(x["_match"]) > 2:
                continue
            co = 1.0
            for p in pair + [x]:
                co *= p["odds"]
            if co > prof["combo_cap"]:
                continue
            pair.append(x)
            if len(pair) == 2:
                break
        if len(pair) == 2:
            co = pair[0]["odds"] * pair[1]["odds"]
            stake = round(unit, 2)
            coupons.append({
                "coupon_type": "A_K2", "picks": pair, "stake": stake,
                "combined_odds": round(co, 3),
                "potential_return": round(stake * co, 2)})
            for p in pair:
                used.add(p["_match"].get("match_id"))

    # 2) Kalan slotlara sıkı-filtreli 3'lüler (kombine tavanlı)
    while len(coupons) < slots:
        sel: list[dict] = []
        for s in picks:
            mid = s["_match"].get("match_id")
            if mid in used or any(p["_match"].get("match_id") == mid for p in sel):
                continue
            if _mbs(s["_match"]) > 3:
                continue
            co = 1.0
            for p in sel + [s]:
                co *= p["odds"]
            if co > prof["combo_cap"]:
                continue
            sel.append(s)
            if len(sel) == 3:
                break
        if len(sel) < 3:
            break
        co = 1.0
        for p in sel:
            co *= p["odds"]
        stake = round(unit, 2)
        coupons.append({
            "coupon_type": "A_K3", "picks": sel, "stake": stake,
            "combined_odds": round(co, 3),
            "potential_return": round(stake * co, 2)})
        for p in sel:
            used.add(p["_match"].get("match_id"))

    return coupons[:slots]


def _diag_write(pid: str, status: str, detail: str) -> None:
    """Teşhis satırı yaz (bağımsız bağlantı — çağıranın transaction'ını bozmaz)."""
    try:
        c = db.connect()
        c.execute("CREATE TABLE IF NOT EXISTS agent_diag "
                  "(ts TEXT, pid TEXT, status TEXT, detail TEXT)")
        c.execute("INSERT INTO agent_diag (ts, pid, status, detail) VALUES (?,?,?,?)",
                  (_now(), pid, status, detail[:300]))
        c.commit()
        c.close()
    except Exception:
        pass


def run_profile(pid: str, place: bool = True) -> list[str]:
    ensure_portfolio(pid)
    prof = PROFILES.get(pid, {})
    eng = PaperEngine(pid)
    tag = f"[{pid.split('_')[0]}]"
    # 🛡 FAIL-LOUD: çöken ajan SESSİZ kalmaz — teşhis tablosuna 🔴 yazılır.
    # (2026-08 dersi: scipy çöküşü haftalarca 'pasiflik' sanıldı.)
    try:
        coupons = build_coupons(pid, eng)
    except Exception as e:
        import traceback
        print(f"{tag} 🔴 TIKANIKLIK: {e}")
        traceback.print_exc()
        _diag_write(pid, "🔴 TIKANIKLIK", f"{type(e).__name__}: {e}")
        return []
    if not coupons:
        print(f"{tag} uygun sinyal yok -> PAS")
        return []
    for c in coupons:
        legs = ", ".join(
            f"{p['_match'].get('home_team','?')[:14]} {p['market']}:{p['pick']}@{p['odds']:.2f}"
            for p in c["picks"])
        print(f"{tag} {c['coupon_type']} oran {c['combined_odds']:.2f} "
              f"stake {c['stake']:.0f} TL -> {legs}")
    if not place:
        return []
    ids = eng.place_coupons(coupons, dry_run=False)
    print(f"{tag} {len(ids)} kupon yerlestirildi.")
    # 🧠 GEREKÇE NOTU: "bu maçı neden seçtim" — her ayağa yazılır.
    # Sonuç ikili (tuttu/tutmadı) ama BİLGİ süreklidir; gerekçe olmadan
    # neyin işe yaradığını değil, yalnız neyin kazandığını biliriz.
    try:
        import reasoning as _rz
        conn_r = db.connect()
        _rz.ensure_columns(conn_r)
        for c, cid in zip(coupons, ids):
            for pk in c.get("picks", []):
                note = _rz.build_reason(pk, prof)
                if not note:
                    continue
                conn_r.execute(
                    "UPDATE paper_bets SET reason=? WHERE coupon_id=? "
                    "AND market=? AND pick=?",
                    (note, cid, pk.get("market"), pk.get("pick")))
        conn_r.commit()
        conn_r.close()
    except Exception as e:
        print(f"{tag} gerekçe yazılamadı: {e}")
    return ids


def diagnose_all() -> list[dict]:
    """🩺 GÜNLÜK TIKANIKLIK TEŞHİSİ — her ajan için: neden oynamıyor?
    Filtrelere DOKUNMAZ; sadece huniyi ölçer ve nedeni kayda geçirir:
    😴 dormant · 🚫 kadro dışı · 🧊 mola · ⏸ limit · 🔒 dönem ·
    ⚪ meşru PAS (0 aday) · 🟠 montaj engeli (aday var, MBS/tavan kesti) ·
    🟢 oynadı/oynayabilir · 🔴 TIKANIKLIK (hata)."""
    eng = PaperEngine("KURUCU_V2")
    conn = db.connect()
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS agent_diag "
                     "(ts TEXT, pid TEXT, status TEXT, detail TEXT)")
        conn.commit()
        matches = [dict(r) for r in conn.execute(
            "SELECT * FROM matches_v2 WHERE is_settled=0 AND kickoff_utc > ? "
            "AND closing_1 IS NOT NULL ORDER BY kickoff_utc ASC LIMIT 300",
            (_now(),)).fetchall()]
        today = _now()[:10]
        out = []

        # 🛰 VERİ HATTI NÖBETÇİSİ (kör nokta #1): fetch çökerse tüm ajanlar
        # "⚪ meşru PAS" görünürdü — sistemik arıza, masum sessizlik sanılırdı.
        # Maliyet: günde TEK ek sorgu (MAX(refreshed_at)); API çağrısı yok.
        pool = len(matches)
        data_broken = False
        try:
            lf = conn.execute("SELECT MAX(refreshed_at) FROM matches_v2").fetchone()[0]
            from datetime import datetime as _dtx
            age_h = ((_dtx.utcnow() - _dtx.fromisoformat(str(lf)[:19])).total_seconds()
                     / 3600.0) if lf else 999.0
        except Exception:
            conn.rollback()
            age_h = 999.0
        # ⏳ SONUÇ KUYRUĞU: biten ama 6 saattir işlenmemiş maç var mı?
        # (auto_settle 90 dk'da bir koşar; kuyruk birikirse kupon sonucu geç
        # gelir ve karne yanıltır. Ölçüldü: medyan 1.2 sa, kuyruk ucu 35.7 sa.)
        try:
            lag_n = conn.execute(
                "SELECT COUNT(DISTINCT m.match_id) FROM matches_v2 m "
                "JOIN paper_bets pb ON pb.match_id=m.match_id "
                "JOIN paper_coupons pc ON pc.coupon_id=pb.coupon_id "
                "WHERE pc.status='open' AND m.is_settled=0 AND m.kickoff_utc < ?",
                ((_dtx.utcnow() - __import__("datetime").timedelta(hours=6))
                 .isoformat(),)).fetchone()[0]
        except Exception:
            conn.rollback()
            lag_n = 0

        if pool == 0 or age_h > 8:
            # 'TIKANIKLIK' kelimesi bilinçli: UI alarm kutusu bunu sayıyor
            sys_st = "🔴 TIKANIKLIK · VERİ HATTI"
            sys_dt = (f"oynanabilir havuz {pool} maç · son fetch {age_h:.0f} sa önce "
                      f"— ajanların sessizliği KENDİ kararı değil, veri yok")
            data_broken = True
        elif lag_n >= 5:
            sys_st = "🟠 SONUÇ KUYRUĞU"
            sys_dt = (f"{lag_n} maç 6+ saattir sonuçsuz (açık kuponlu) — "
                      f"karne geç güncelleniyor · havuz {pool} maç")
        elif pool < 25:
            sys_st = "🟠 VERİ ZAYIF"
            sys_dt = f"havuz {pool} maç (son fetch {age_h:.0f} sa) — seçenek dar"
        else:
            sys_st = "🟢 VERİ AKIYOR"
            sys_dt = (f"{pool} oynanabilir maç · son fetch {age_h:.0f} sa önce · "
                      f"sonuç kuyruğu {lag_n}")
        conn.execute("INSERT INTO agent_diag (ts, pid, status, detail) VALUES (?,?,?,?)",
                     (_now(), "SISTEM", sys_st, sys_dt))
        out.append({"pid": "SISTEM", "status": sys_st, "detail": sys_dt})
        print(f"[DIAG·SİSTEM] {sys_st} — {sys_dt}")

        for pid, prof in PROFILES.items():
            tag = f"[DIAG·{pid.split('_')[0]}]"
            status, detail = "", ""
            try:
                if prof.get("retired"):
                    status, detail = "🏁 EMEKLİ", ("geriye dönük test: iddaa "
                                                  "fiyatlarıyla kârlı hücre yok")
                elif prof.get("dormant"):
                    status, detail = "😴 DORMANT", "sezona kadar bilinçli uyku"
                elif _is_benched(conn, pid):
                    status, detail = "🚫 KADRO DIŞI", "sözleşme feshi"
                elif _loss_streak(conn, pid, prof["loss_streak"]):
                    status, detail = "🧊 MOLA", f"{prof['loss_streak']} ardışık kayıp (48sa)"
                else:
                    _era = era_start(conn, pid)
                    _ec = " AND created_at >= ?" if _era else ""
                    _ep = (_era,) if _era else ()
                    n_today = conn.execute(
                        "SELECT COUNT(*) FROM paper_coupons WHERE portfolio_id=? "
                        "AND session_date=?" + _ec,
                        (pid, _now()[:10]) + _ep).fetchone()[0]
                    n_open = conn.execute(
                        "SELECT COUNT(*) FROM paper_coupons WHERE portfolio_id=? "
                        "AND status='open'" + _ec, (pid,) + _ep).fetchone()[0]
                    if n_today >= prof["max_daily"]:
                        status, detail = "🟢 OYNADI", f"bugün {n_today}/{prof['max_daily']} kupon"
                    elif n_open >= prof["max_open"]:
                        status, detail = "⏸ AÇIK LİMİT", f"açık {n_open}/{prof['max_open']}"
                    else:
                        per = PaperEngine(pid).manage_period(pid)
                        if not per["can_bet"]:
                            status, detail = "🔒 DÖNEM", per["status"]
                        else:
                            mode = prof.get("mode")
                            if mode == "council":
                                picks = _council_candidates(prof, tag, matches, eng)
                            elif mode == "midband":
                                picks = _midband_candidates(prof, tag, matches)
                            elif mode == "joker":
                                picks = _joker_candidates(prof, tag, matches)
                            elif mode == "fade":
                                picks = _fade_candidates(prof, tag)
                            elif mode == "popular":
                                picks = _popular_candidates(prof, tag)
                            elif mode == "multiplier":
                                # 🔴 KIRMIZI TAKIM: kendi veri hattı
                                # (market_odds), matches_v2 havuzu değil.
                                # Bu dal eksikti; kırmızı ajanlar
                                # _engine_candidates'e düşüyor ve teşhisleri
                                # yanlış çıkıyordu.
                                picks = _multiplier_candidates(prof, tag)
                            elif mode == "turuncu":
                                # 🟠 TURUNCU: kendi model + fiyat hattı
                                import turuncu_agent as _ta
                                picks = _ta.adaylar(prof, tag)
                            else:
                                picks = _engine_candidates(prof, tag, matches, eng)
                            if not picks:
                                status = "⚪ MEŞRU PAS"
                                detail = (f"{len(matches)} maç tarandı, "
                                          f"0 profil-geçen aday")
                                if mode == "multiplier":
                                    # ÖLÇÜLDÜ: iddaa kombo pazarlarında
                                    # korelasyonu doğru fiyatlıyor
                                    # (1X2_OU +%0.1 · 1X2_BTTS −%0.3 ·
                                    # OU_BTTS −%1.2 sapma, 9.612 maça karşı).
                                    # Marj %18.6-20.4 → net −%17. Sessizlik
                                    # arıza değil, doğru cevap.
                                    detail = (
                                        f"kombo pazarında eşiği geçen aday yok "
                                        f"({prof.get('combo_market','?')}) — "
                                        f"ÖLÇÜLDÜ: iddaa korelasyonu doğru "
                                        f"fiyatlıyor, marj ~%19 · sürekli model "
                                        f"sahte edge üretmiyor")
                                if mode == "turuncu":
                                    detail = (
                                        "bağımsız skor modeli: eşiği geçen aday "
                                        "yok (" + ", ".join(prof.get("tur_pazar", ()))
                                        + ") — keşif, model sınavı geçmedi")
                                if data_broken:
                                    detail += " · ⚠️ SEBEP SİSTEMİK: veri hattı kesik"
                            else:
                                picks.sort(key=_sort_key(prof), reverse=True)
                                cps = _assemble_coupons(
                                    prof, per["period_start_bankroll"], picks)
                                if cps:
                                    status = "🟢 OYNAYABİLİR"
                                    detail = (f"{len(picks)} aday → {len(cps)} kupon "
                                              f"kurar (bugün {n_today}/{prof['max_daily']})")
                                else:
                                    status = "🟠 MONTAJ ENGELİ"
                                    # sebebi somutlaştır: MBS dağılımı + tavan
                                    mbss = sorted(_mbs(x["_match"]) for x in picks)
                                    tek_ok = sum(1 for v in mbss if v == 1)
                                    detail = (
                                        f"{len(picks)} aday (MBS {mbss[:6]}) · "
                                        f"tek oynanabilir {tek_ok} · "
                                        f"kombine tavanı {prof['combo_cap']:.2f} — "
                                        f"iddaa MBS kuralı yeterli ayak vermiyor")
            except Exception as e:
                status, detail = "🔴 TIKANIKLIK", str(e)[:120]
            conn.execute("INSERT INTO agent_diag (ts, pid, status, detail) "
                         "VALUES (?,?,?,?)", (_now(), pid, status, detail))
            out.append({"pid": pid, "status": status, "detail": detail})
            print(f"{tag} {status} — {detail}")

        # 👑 KURUCU (kendi auto_play hattı — PROFILES'da yok ama ligde yarışıyor)
        try:
            k_era = era_start(conn, "KURUCU_V2")
            k_ec = " AND created_at >= ?" if k_era else ""
            k_ep = (k_era,) if k_era else ()
            k_today = conn.execute(
                "SELECT COUNT(*) FROM paper_coupons WHERE portfolio_id='KURUCU_V2' "
                "AND session_date=?" + k_ec, (_now()[:10],) + k_ep).fetchone()[0]
            kb = conn.execute(
                "SELECT current_bankroll, initial_bankroll FROM paper_portfolio "
                "WHERE portfolio_id='KURUCU_V2'").fetchone()
            if kb and (kb[0] or 0) < (kb[1] or 1) * 0.50:
                k_st, k_dt = "🛑 TABAN FRENİ", f"kasa {kb[0]:.0f} < %50 taban — koruma modu"
            elif k_today:
                k_st, k_dt = "🟢 OYNADI", f"bugün {k_today} kupon (auto_play hattı)"
            else:
                k_st, k_dt = "⚪ BEKLEMEDE", "auto_play penceresi (06:00/15:00 UTC)"
            conn.execute("INSERT INTO agent_diag (ts, pid, status, detail) "
                         "VALUES (?,?,?,?)", (_now(), "KURUCU_V2", k_st, k_dt))
            out.append({"pid": "KURUCU_V2", "status": k_st, "detail": k_dt})
            print(f"[DIAG·KURUCU] {k_st} — {k_dt}")
        except Exception as e:
            conn.rollback()
            print(f"[DIAG·KURUCU] okunamadı: {e}")
        conn.commit()
        return out
    finally:
        conn.close()


def preflight() -> list[str]:
    """🛡 KALKAN: her koşudan önce tüm ajanların aday üretebildiğini doğrula.
    Import/bağımlılık/şema kaynaklı çöküşü İLK koşuda yakalar ve 🔴 yazar.
    Filtrelere dokunmaz — sadece 'çöküyor mu?' sorusunu yanıtlar."""
    problems: list[str] = []
    conn = db.connect()
    try:
        rows = conn.execute(
            "SELECT * FROM matches_v2 WHERE is_settled=0 AND kickoff_utc > ? "
            "AND closing_1 IS NOT NULL ORDER BY kickoff_utc LIMIT 60",
            (_now(),)).fetchall()
        matches = [dict(r) for r in rows]
    except Exception as e:
        conn.rollback()
        matches = []
        problems.append(f"maç sorgusu: {e}")
    finally:
        conn.close()

    for pid, prof in PROFILES.items():
        if prof.get("dormant") or prof.get("retired"):
            continue
        try:
            eng = PaperEngine(pid)
            mode = prof.get("mode")
            if mode == "council":
                _council_candidates(prof, f"[pre:{pid}]", matches, eng)
            elif mode == "midband":
                _midband_candidates(prof, f"[pre:{pid}]", matches)
            elif mode == "joker":
                _joker_candidates(prof, f"[pre:{pid}]", matches)
            elif mode == "fade":
                _fade_candidates(prof, f"[pre:{pid}]")
            elif mode == "popular":
                _popular_candidates(prof, f"[pre:{pid}]")
            elif mode == "multiplier":
                _multiplier_candidates(prof, f"[pre:{pid}]")
            elif mode == "turuncu":
                import turuncu_agent as _ta
                _ta.adaylar(prof, f"[pre:{pid}]")
            else:
                _engine_candidates(prof, f"[pre:{pid}]", matches, eng)
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
            problems.append(f"{pid} → {msg}")
            _diag_write(pid, "🔴 TIKANIKLIK", f"preflight: {msg}")
            print(f"[PREFLIGHT] 🔴 {pid}: {msg}")
    if problems:
        print(f"[PREFLIGHT] 🔴 {len(problems)} ajan TIKALI — düzeltilmeden "
              f"ceza kesilmez, ölçüm geçersizdir.")
    else:
        print(f"[PREFLIGHT] ✅ {len(PROFILES)} profil temiz — tıkanıklık yok.")
    return problems


def start_era(era_no: int = 2, bankroll: float = 1000.0,
              include_kurucu: bool = True, takim: str | None = None) -> None:
    """🗓 YENİ ERA: mevcut karne ARŞİVLENİR (kuponlar/journal aynen kalır),
    herkes aynı gün · aynı kasa · aynı sabit bahisle yeniden yarışır.
    Gerekçe: Era-1 kıyası kirli — kimi ajan %-stake, kimi köprü yarım stake,
    kimi de çöken motorla 'oynamamış' sayıldı. Kontrollü deney ancak ortak
    başlangıçla mümkün."""
    conn = db.connect()
    try:
        ensure_contract_columns(conn)
        now = _now()
        if takim:
            # TAKIM BAZLI ERA: yalnız o takımın ajanları sıfırlanır, diğerleri
            # dönemlerini SÜRDÜRÜR. Gerekçe: bir takımın kuralı değişince
            # eski kuralla açılmış bahisler karneyi kirletir ve ölçüm
            # yanıltır — ama bu, diğer takımların biriktirdiği veriyi
            # çöpe atmayı gerektirmez. (01.11.2026: TOTO'nun kârlılık şartı
            # değişti; TOTOCU'nun 2 bahsi eski kuralla açılmıştı.)
            # EMEKLİ ajan sıfırlanmaz: karnesi, neden emekli edildiğinin
            # KANITIDIR. Sıfırlarsak AYKIRI'nın "ayrışma kovalamak işe
            # yaramadı" kaydı silinir ve aynı hipotez bir süre sonra
            # yeniden denenir.
            field = [p for p, v in PROFILES.items()
                     if v.get("takim", "mavi") == takim and not v.get("retired")]
        else:
            field = list(PROFILES) + (["KURUCU_V2"] if include_kurucu else [])
        print(f"[ERA] 🗓 ERA-{era_no}"
              + (f" · YALNIZ '{takim}' takımı" if takim else "")
              + f" başlıyor — {len(field)} oyuncu, {bankroll:.0f} TL, "
                f"sabit 100 TL bahis")
        for pid in field:
            if pid in PROFILES:          # KURUCU_V2'nin profili yok (kendi hattı)
                ensure_portfolio(pid, conn)
            n, mean, lcb = flat_skill(conn, pid, era=era_start(conn, pid))
            row = conn.execute(
                "SELECT current_bankroll, initial_bankroll FROM paper_portfolio "
                "WHERE portfolio_id=?", (pid,)).fetchone()
            cur = (row[0] or 0) if row else 0
            init = (row[1] or 0) if row else 0
            karne = (f"{n} karar kuponu · flat ROI "
                     f"{(mean*100):+.1f}%" if mean is not None else
                     f"{n} karar kuponu")
            _journal(conn, pid, f"📦 ERA-{era_no - 1} ARŞİVLENDİ",
                     f"Kapanış: kasa {cur:.0f}/{init:.0f} TL · {karne}. "
                     f"Kuponlar ve journal arşivde kalır; skor/kasa sıfırlanır. "
                     f"ERA-{era_no}: herkes {bankroll:.0f} TL + sabit 100 TL "
                     f"bahisle aynı gün başlar (kontrollü yarış).")
            conn.execute(
                "UPDATE paper_portfolio SET initial_bankroll=?, current_bankroll=?, "
                "peak_bankroll=?, total_staked=0, total_return=0, total_coupons=0, "
                "won_coupons=0, total_bets=0, total_wins=0, benched=0, ihtar_count=0, "
                "era_start=?, era_no=?, updated_at=? WHERE portfolio_id=?",
                (bankroll, bankroll, bankroll, now, era_no, now, pid))
            print(f"[ERA]   {pid:12s} arşiv: {karne} → sıfırlandı")
        # lisanslar da sıfırdan (beceri yeni erada kanıtlanır)
        try:
            if takim:
                q = ",".join("?" * len(field)) or "''"
                conn.execute(f"DELETE FROM agent_license WHERE pid IN ({q})",
                             tuple(field))
            else:
                conn.execute("DELETE FROM agent_license")
        except Exception:
            conn.rollback()
        # Lig saati YALNIZ genel erada sıfırlanır. Takım bazlı sıfırlamada
        # diğer takımların sözleşme saati işlemeye devam etmeli — yoksa tek
        # takımı yenilemek bütün ligin değerlendirmesini erteler.
        if not takim:
            conn.execute("UPDATE paper_portfolio SET last_review=? "
                         "WHERE portfolio_id='PAPER_V1'", (now,))
        conn.commit()
        print(f"[ERA] ✅ ERA-{era_no} kuruldu. İlk lig değerlendirmesi 7 gün sonra.")
    finally:
        conn.close()


def run_all(place: bool = True) -> dict:
    print(f"[AGENTS] === run_all basladi ({len(PROFILES)} profil) ===")
    # Sözleşme kolonlarını EN BAŞTA garanti et (eksik kolon → abort zinciri)
    try:
        conn = db.connect()
        ensure_contract_columns(conn)
        conn.close()
    except Exception as e:
        print(f"[AGENTS] kolon garanti hatasi: {e}")
    # 🛡 Kalkan: koşudan önce tıkanıklık taraması (sessiz çökme imkânsız)
    try:
        preflight()
    except Exception as e:
        print(f"[PREFLIGHT] HATA: {e}")
    out = {}
    # ⚠️ AJAN BAŞINA SÜRE ÖLÇÜLÜYOR. Sebebi ölçülmüş bir olay:
    # yerelde tek ajanın (KALKAN_V1) aday üretimi 594 saniye sürüyordu —
    # pazar sorgusu maçı CAST'li eşitlikle arıyor ve ifadeye sarılı sütun
    # indeksi kullanılamaz kılıyor (plan tam tarama). Yerel anlık
    # görüntüye ifade indeksi eklenerek 0,2 sn'ye indi, ama ÜRETİMDEKİ
    # (PostgreSQL) aynı sorgu ölçülmedi.
    # Süre yazılmadan log'dan tek ajanın payı görülemiyordu: yavaşlık
    # hata vermiyor, sadece saatlik iş uzuyor — yani sessiz kalıyor.
    sureler: list = []
    for pid in PROFILES:
        _t0 = time.perf_counter()
        try:
            out[pid] = run_profile(pid, place=place)
        except Exception as e:
            print(f"[{pid}] HATA: {e}")
            out[pid] = []
        sureler.append((time.perf_counter() - _t0, pid))
    n_total = sum(len(v) for v in out.values())
    sureler.sort(reverse=True)
    _top = sum(s for s, _ in sureler)
    print(f"[AGENTS] === run_all bitti: {n_total} kupon · "
          f"{_top:.1f} sn ===")
    # En pahalı üç ajan: darbogaz ayrı bir ölçüm koşusu gerektirmeden
    # her saat log'a düşsün.
    for s, pid in sureler[:3]:
        if s >= 1.0:
            print(f"[AGENTS] en pahalı · {pid}: {s:.1f} sn "
                  f"(%{s / max(_top, 1e-9) * 100:.0f})", flush=True)
    # 💓 HEARTBEAT: worker'ın ajanları gerçekten koşturduğunun DB kanıtı
    # (UI Sistem Sağlığı 'Son Ajan Koşusu' bunu okur — log görünmese de iz kalır)
    try:
        conn = db.connect()
        conn.execute("CREATE TABLE IF NOT EXISTS agent_runs "
                     "(ts TEXT, coupons INTEGER, detail TEXT)")
        conn.execute("INSERT INTO agent_runs (ts, coupons, detail) VALUES (?,?,?)",
                     (_now(), n_total,
                      ",".join(f"{k.split('_')[0]}:{len(v)}" for k, v in out.items())))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[AGENTS] heartbeat yazilamadi: {e}")
    # 🎫 Lisans terfi kontrolü: flat-LCB kanıtı → 500/1000 TL stake izni
    try:
        manage_licenses()
    except Exception as e:
        print(f"[LISANS] HATA: {e}")
    # 🩺 Tıkanıklık teşhisi (10 saatte bir — iki auto_play penceresine denk
    # düşer; filtrelere dokunmaz, sadece ölçer. Maliyet: CPU + birkaç sorgu.)
    try:
        conn = db.connect()
        conn.execute("CREATE TABLE IF NOT EXISTS agent_diag "
                     "(ts TEXT, pid TEXT, status TEXT, detail TEXT)")
        last = conn.execute("SELECT MAX(ts) FROM agent_diag").fetchone()[0]
        conn.close()
        from datetime import datetime as _dt, timedelta as _td
        due = True
        if last:
            try:
                due = (_dt.utcnow() - _dt.fromisoformat(str(last)[:19])) > _td(hours=10)
            except Exception:
                pass
        if due:
            diagnose_all()
    except Exception as e:
        print(f"[DIAG] HATA: {e}")

    # 📜 Sözleşme ligi — haftalık saat dolduysa değerlendir (dolmadıysa sessiz)
    try:
        review_league()
    except Exception as e:
        print(f"[LIG] REVIEW HATA: {e}")
    return out


if __name__ == "__main__":
    run_all(place="--place" in sys.argv)


def kendi_testi() -> list[str]:
    """SARI/YEŞİL pazar modunun VERİTABANISIZ parçaları.

    Burada sınanan şey aday sayısı değil (o denetimin üreteç aşamasında),
    saf matematiktir: Poisson çözücü, Çifte Şans normalizasyonu ve pazar
    eşlemesinin sonuçlandırmayla UYUMU.

    ⚠️ Eşleme uyumu şart: _PAZAR_ESLEME bir pick üretir ve onu
    paper_engine sonuçlandırır. İkisi ayrışırsa bahis açılır, kapanmaz ve
    ajan sonsuza dek ölçülemez kalır — sessiz arıza.
    """
    hata = []
    # 1) Poisson: lam büyüdükçe P(X>=k) artmalı; sınırlar [0,1]
    a = _poisson_ust(1.0, 3)
    b = _poisson_ust(3.0, 3)
    if not (0.0 < a < b < 1.0):
        hata.append(f"Poisson monoton değil: lam=1 {a:.4f} · lam=3 {b:.4f}")
    if _poisson_ust(2.0, 0) != 1.0:
        hata.append("P(X>=0) 1,0 olmalı")

    # 2) lam çözücü: çözdüğü lam, verilen olasılığı geri vermeli
    for p in (0.35, 0.50, 0.65):
        lam = _lambda_coz(p)
        if lam is None:
            hata.append(f"lam çözülemedi p={p}")
            continue
        geri = _poisson_ust(lam, 3)
        if abs(geri - p) > 1e-3:
            hata.append(f"lam çözücü tutarsız: p={p} → {geri:.4f}")
    if _lambda_coz(0.0) is not None or _lambda_coz(1.0) is not None:
        hata.append("sınır olasılıkta lam None dönmeli")

    # 3) Çifte Şans 2,0'a normalize olmalı (seçimler birbirini DIŞLAMAZ).
    #    1,0 alınsaydı marj %134 görünürdü — ölçümde tam bu çıkmıştı.
    if _PAZAR_TOPLAM.get("DC") != 2.0:
        hata.append("DC toplamı 2,0 olmalı")
    if _PAZAR_TOPLAM.get("OU1.5", 1.0) != 1.0:
        hata.append("iki yollu pazar 1,0'a normalize olmalı")

    # 4) EŞLEME ↔ SONUÇLANDIRMA uyumu: üretilen her pick gerçekten
    #    sonuçlanabilmeli ('void' dönerse bahis asla kapanmaz)
    try:
        import paper_engine as _pe
        for kod, harita in _PAZAR_ESLEME.items():
            for sec, (mkt, pick) in harita.items():
                r = _pe.PaperEngine._determine_outcome(
                    None, {"market": mkt, "pick": pick}, 2, 1)
                if r not in ("won", "lost"):
                    hata.append(f"{kod}/{sec} → {mkt}/{pick} "
                                f"sonuçlanmıyor ({r})")
    except Exception as e:
        hata.append(f"eşleme sınavı: {type(e).__name__}: {e}")

    # 5) Her yeni takımın RASTGELE kontrolü olmalı — bu projenin standardı
    for takim in ("sari", "yesil"):
        uye = [p for p, v in PROFILES.items() if v.get("takim") == takim]
        if not uye:
            hata.append(f"{takim} takımı boş")
            continue
        if not any(PROFILES[p].get("pazar_rastgele") for p in uye):
            hata.append(f"{takim} takımının rastgele kontrolü YOK — "
                        f"ajanları neye karşı ölçeceğiz?")
    return hata
