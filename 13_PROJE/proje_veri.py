"""
PROJE · PLAN VERİSİ — ÖLÇÜME OTURTULMUŞ SÜRÜM (28.11.2026)
============================================================
Kullanıcı kararı 28.11.2026:
  "Proje daha hırslı olduğunu görmüş olduk; daha az hırslı, daha düşük
   getirili ama daha az riskli bir yere taşıyabiliriz. Portföy mantığı
   gibi deniyoruz, açık sistem, geri besleme ile ilerliyoruz."
  "Proje parametrelerini ve planı değiştirebilirsin; gerçekçi şekilde
   beklenti ve operasyonları yönetelim."

⚠️ İLK PLAN NEDEN DEĞİŞTİ — ölçümle, tahminle değil:
    ilk plan varsayımı   p = 0,90 · oran 1,80 · yield +%62
    ölçülen (plan bandı) p = 0,36 · oran 1,75 · ROI  −%38,4   (n=555)
Planın hedeflediği 1,50–2,20 bandı, ölçülen EN KÖTÜ banttır.
Sunulan 990 kupon KUPON düzeyinde ölçüldüğünde:
    az riskli  <1,50   n=380 · p %77,1 · ROI  −%1,6
    orta  1,50-2,20    n=555 · p %35,9 · ROI −%38,4
    yüksek     >2,20   n= 55 · p %27,3 · ROI −%14,6

Bu sürüm planı AZ RİSKLİ sınıfın ölçülen davranışına oturtur.
⚠️ Ve bu KÂR VAADİ DEĞİLDİR: az riskli sınıf da eksidir (−%1,6), yalnızca
başabaştan ayırt edilemeyecek kadar yakındır (%95 aralığı −%6,0…+%4,9).
Planın hedefi bu yüzden PARA değil, KANIT: önce ileri ölçümde artı bir
kenar göster, para hedefi ancak ondan sonra anlam kazanır.
"""
from __future__ import annotations

import math

# ── ARŞİV: İLK PLAN (28.11.2026'da bırakıldı) ───────────────────────
# Silinmiyor; "ne vaat edilmişti, ölçüm ne dedi" karşılaştırması için
# duruyor. Proje · 2027 Plan sayfası ikisini yan yana gösterir.
ILK_PLAN_P = 0.90
ILK_PLAN_ORAN = 1.80
ILK_PLAN_YIELD = ILK_PLAN_P * ILK_PLAN_ORAN - 1.0        # +0,62
ILK_PLAN_NOT = (
    "p=0,90 · oran 1,80 · yield +%62 varsayıyordu. O bandın ölçülen "
    "karnesi: p=%35,9 · ROI −%38,4 (n=555). Varsayım 54 puan uzaktaydı.")

# ── ÖLÇÜLEN TEMEL (az riskli sınıf, 28.11.2026) ─────────────────────
OLCUM_N = 380
PLAN_P = 0.771          # ölçülen isabet
PLAN_ORAN = 1.29        # ölçülen ortalama kupon oranı
PLAN_YIELD = PLAN_P * PLAN_ORAN - 1.0                    # ≈ −0,005
# Sınıf p'sinin belirsizliği (binom): yield aralığını bundan türetiyoruz.
OLCUM_SE = math.sqrt(PLAN_P * (1 - PLAN_P) / OLCUM_N)
YIELD_ALT = (PLAN_P - 1.96 * OLCUM_SE) * PLAN_ORAN - 1.0
YIELD_UST = (PLAN_P + 1.96 * OLCUM_SE) * PLAN_ORAN - 1.0

# Risk tavanı: kupon oranı bu sınırın ALTINDA kalır (ölçülen kırılma).
RISK_TAVANI = 1.50

GUVENLIK_PAYI = 1.15
BANKROLL_KATSAYI = 10
BASLANGIC_SERMAYE = 5000      # kullanıcı kararı 28.11.2026
YEDEK_SERMAYE = 0
VERGI_ORANI = 0.20

# ── PARA PLANI ──────────────────────────────────────────────────────
KUPON_AY = 120                # üretim kapasitesi (ölçülen hıza yakın)

# ⚠️ PAY (STAKE) KÖTÜ SENARYOYA GÖRE SEÇİLDİ, iyimsere göre değil.
# 5.000 ₺ ve yılda 1.440 kupon için yıl sonu:
#     pay  25 ₺ (%0,5)  kötü 2.840 · merkez 4.805 · iyi  6.764
#     pay  50 ₺ (%1,0)  kötü   680 · merkez 4.610 · iyi  8.528
#     pay  75 ₺ (%1,5)  kötü −1.480 → KASA BİTER
#     pay 100 ₺ (%2,0)  kötü −3.640 → KASA BİTER
# Kötü senaryoyu (yield −%6,0, ölçülen aralığın alt ucu) yıl sonuna
# taşıyan en büyük pay 55 ₺. 50 ₺ seçildi: yuvarlak ve bir miktar pay
# bırakıyor. Kasa büyürse pay da ölçülen yield'le birlikte büyür —
# önce büyütüp sonra ölçmek, ilk planın hatasının tekrarı olurdu.
STAKE = 50
STAKE_ORAN = STAKE / BASLANGIC_SERMAYE                   # %1,0

# Tek kuponun getiri dalgalanması (1 TL bahis başına standart sapma).
# Yol tahminlerinin yanına yazılır: ortalama bir şey söyler, dalgalanma
# başka bir şey. ±1sd ≈ 1.028 ₺/yıl (50 ₺ payda).
TEK_KUPON_SD = math.sqrt(
    PLAN_P * (PLAN_ORAN - 1) ** 2 + (1 - PLAN_P) * 1.0 - PLAN_YIELD ** 2
) if True else 0.0

# ⚠️ KILL-SWITCH EŞİKLERİ YENİDEN TÜRETİLDİ.
# Eski eşikler (%75 / %70) p=0,90 varsayımına göre konmuştu. Ölçülen
# sınıfta p=%77,1; o eşikler ŞANS ESERİ %41 ve %14 olasılıkla yanıyordu
# — yani alarm değil gürültüydüler. Yeni eşikler sınıf p'sinin 2
# standart hata altında: gerçek bir bozulmayı gösterir, dalgalanmayı
# değil.
KS1_PENCERE = 20
KS2_PENCERE = 40
KS1_ESIK = round(PLAN_P - 2 * math.sqrt(PLAN_P * (1 - PLAN_P) / KS1_PENCERE), 2)
KS2_ESIK = round(PLAN_P - 2 * math.sqrt(PLAN_P * (1 - PLAN_P) / KS2_PENCERE), 2)

# İleri ölçüm sınırı — kural bu veriden çıkarıldı, sınavı sonrası.
ILERI_TARIH = "2026-11-28"

PARAMETRE_ACIKLAMA = [
    ("Kupon isabet oranı (p)", PLAN_P,
     f"ÖLÇÜLEN (az riskli sınıf, n={OLCUM_N}). Varsayım değil."),
    ("Efektif kupon oranı (o)", PLAN_ORAN,
     "ÖLÇÜLEN ortalama. Hedef değil, sınıfın doğal seviyesi."),
    ("Risk tavanı", RISK_TAVANI,
     "Kupon oranı bunun ALTINDA kalır. Hedef tutturma yok."),
    ("Kupon başına yield", PLAN_YIELD,
     f"p×o−1. %95 aralığı {YIELD_ALT*100:+.1f}%…{YIELD_UST*100:+.1f}% — "
     f"başabaştan ayırt edilemiyor."),
    ("Güvenlik payı", GUVENLIK_PAYI, "Stake %15 fazla."),
    ("Bankroll katsayısı", BANKROLL_KATSAYI, "Masada = stake × bu."),
    ("Vergi oranı", VERGI_ORANI, "Şans oyunu ikramiye kesintisi."),
    ("Kill-switch 1 (son 20)", KS1_ESIK,
     "ÖLÇÜLEN p − 2SE. Eski %75 eşiği şansa bağlı %41 yanıyordu."),
    ("Kill-switch 2 (son 40)", KS2_ESIK,
     "ÖLÇÜLEN p − 2SE. Eski %70 eşiği şansa bağlı %14 yanıyordu."),
]

# ── PLAN: ÖNCE KANIT, SONRA PARA ────────────────────────────────────
# (ay, faz, para hedefi, kupon/ay, amaç)
# ⚠️ Para hedefi KANIT GELENE KADAR SIFIR. Eksi yield'de para hedefi
# koymak, matematiksel olarak tutturulamayacak bir sayıyı plana yazmaktır
# — ilk planın hatası tam buydu.
AYLIK = [
    ("Aralık", "Faz 1 — İleri ölçüm", 0, 120,
     "Az riskli üretim koşar, SONUÇ BEKLENİR. Kağıt üzerinde."),
    ("Ocak", "Faz 1 — İleri ölçüm", 0, 120,
     "150+ sonuçlanmış kuponda ileri yield ölçülür."),
    ("Şubat", "Faz 2 — Karar", 0, 120,
     "İleri yield'in %95 alt sınırı artı mı? Değilse Faz 1 sürer."),
    ("Mart", "Faz 3 — Küçük gerçek para", 0, 120,
     "Yalnız kanıt varsa: en küçük birimle prova."),
    ("Nisan", "Faz 3 — Küçük gerçek para", 0, 120,
     "Ölçülen yield ile stake hesaplanır; hedef ondan TÜRER."),
    ("Mayıs", "Faz 4 — Ölçülü büyüme", 0, 150,
     "Büyüme yalnız ölçülen kenar kadar."),
    ("Haziran", "Faz 4 — Ölçülü büyüme", 0, 150, "Aynı disiplin."),
    ("Temmuz", "Faz 4 — Ölçülü büyüme", 0, 150, "Aynı disiplin."),
    ("Ağustos", "Faz 4 — Ölçülü büyüme", 0, 150, "Aynı disiplin."),
    ("Eylül", "Faz 4 — Ölçülü büyüme", 0, 180, "Aynı disiplin."),
    ("Ekim", "Faz 4 — Ölçülü büyüme", 0, 180, "Aynı disiplin."),
    ("Kasım", "Faz 5 — Yıl kapanışı", 0, 180,
     "Yıl özeti: kenar var mı, nerede, ne kadar?"),
]

GOREVLER = [
    ("1.1", "Faz 1", "Az riskli üretimi canlıda koştur (risk tavanı 1,50)",
     "Günlük üretimin %80+'ı az riskli sınıfta", "YAZILIM"),
    ("1.2", "Faz 1", "İleri ölçüm sayacını izle",
     f"{ILERI_TARIH} sonrası 150+ sonuçlanmış kupon", "YAZILIM"),
    ("1.3", "Faz 1", "Mevcut merdiveni kontrol olarak yan yana koştur",
     "İki ürünün karnesi ayrı ayrı okunabiliyor", "YAZILIM"),
    ("1.4", "Faz 1", "Kuponları işaretle (oynadım/atladım)",
     "İşaretsiz oran %20'nin altında", "Ferhan"),
    ("2.1", "Faz 2", "İleri yield'i %95 aralığıyla hesapla",
     "Alt sınır artı mı, değil mi — net cevap", "YAZILIM"),
    ("2.2", "Faz 2", "Artı değilse iyileştirme kulvarını seç",
     "veri · model · uygulama içinden biri seçildi", "Ferhan"),
    ("2.3", "Faz 2", "★ işaret kuralını ölç",
     "★ olanlar işaretsizlerden anlamlı iyi mi?", "YAZILIM"),
    ("3.1", "Faz 3", "En küçük birimle gerçek para provası",
     "20+ kupon gerçek parayla oynandı", "Ferhan"),
    ("3.2", "Faz 3", "Gerçek ile kağıt arasındaki farkı ölç",
     "Fiyat kayması ve kaçırılan kupon sayıldı", "YAZILIM"),
    ("3.3", "Faz 3", "Stake'i ÖLÇÜLEN yield'den türet",
     "Stake formülü elle girilen hedefe değil ölçüme bağlı", "YAZILIM"),
    ("4.1", "Faz 4", "Büyümeyi ölçülen kenarla sınırla",
     "Stake artışı kenar artışını geçmedi", "Ferhan"),
    ("4.2", "Faz 4", "Kill-switch eşiklerini yeniden türet",
     "Eşikler güncel p'ye göre 2SE altında", "YAZILIM"),
    ("5.1", "Faz 5", "Yıl özeti: kenar var mı, nerede?",
     "Tek sayfalık özet yazıldı", "YAZILIM"),
]

KURALLAR = [
    ("Üretim", f"Kupon oranı {RISK_TAVANI:.2f} ALTINDA kalır — "
     "hedef tutturma yok, risk tavanı var."),
    ("Üretim", "Ayak sayısı sonuçtur, amaç değil: her ayak kendi "
     "(p×oran) çarpanını getirir, hepsi 1'in altındayken ayak eklemek "
     "beklenen değeri düşürür."),
    ("Üretim", "Ayaklar farklı takımlardan karma olur — çarpım kuralı "
     "bağımsızlık varsayar."),
    ("Para", "Kanıt gelene kadar para hedefi YOK. Eksi yield'de hedef "
     "yazmak tutturulamayacak sayıyı plana koymaktır."),
    ("Para", "Stake ölçülen yield'den TÜRER, elle girilmez."),
    ("Para", "Telafi kuponu, duygusal kupon, plan dışı maç yok."),
    ("Ölçüm", f"İleri ölçüm {ILERI_TARIH} tarihinde başladı; öncesi iç "
     "örneklemdir ve kanıt sayılmaz."),
    ("Ölçüm", "Ölçüm birimi KUPON. Ajanlar ve tek tek maçlar altyapıdır."),
    ("Kill-switch", f"K-S1: son {KS1_PENCERE} kuponda p < "
     f"%{KS1_ESIK*100:.0f} → stake yarıya."),
    ("Kill-switch", f"K-S2: son {KS2_PENCERE} kuponda p < "
     f"%{KS2_ESIK*100:.0f} → DUR, yeniden kalibre et."),
]


def para_plani(baslangic: float = None, stake: float = None,
               kupon_ay: int = None) -> list[dict]:
    """5.000 ₺ ile başlayınca nereye gidiyor? ÜÇ YOL.

    ⚠️ TEK SAYI VERİLMİYOR, bilerek. Ölçülen yield −%0,54 ve %95
    aralığı −%6,0 … +%4,9. Tek bir "yıl sonu kasası" yazmak, aralığın
    ortasını kesinlik gibi sunmak olurdu. Üç yol: ölçümün alt ucu,
    nokta tahmini, üst ucu.

    Dalgalanma ayrıca yazılıyor: ortalama bir şey, savrulma başka şey.
    """
    b0 = float(baslangic if baslangic is not None else BASLANGIC_SERMAYE)
    st = float(stake if stake is not None else STAKE)
    ka = int(kupon_ay if kupon_ay is not None else KUPON_AY)
    yollar = (("kotu", YIELD_ALT), ("merkez", PLAN_YIELD), ("iyi", YIELD_UST))
    kasa = {ad: b0 for ad, _ in yollar}
    out = []
    for i, satir in enumerate(AYLIK, start=1):
        ay, faz = satir[0], satir[1]
        d = {"ay": ay, "faz": faz, "kupon": ka, "stake": st}
        for ad, y in yollar:
            kasa[ad] += ka * st * y
            # Kasa bitince oyun biter; eksi kasa diye bir şey yok.
            d[ad] = max(0.0, kasa[ad])
            if kasa[ad] <= 0:
                kasa[ad] = 0.0
        # Birikimli dalgalanma: ±1sd, i ay sonra
        d["dalga"] = TEK_KUPON_SD * st * math.sqrt(ka * i)
        out.append(d)
    return out


def aylik_hesap(yield_: float, guvenlik: float = GUVENLIK_PAYI) -> list[dict]:
    """Aylık tabloyu VERİLEN yield ile hesapla.

    ⚠️ Para hedefi SIFIRSA stake de hesaplanmaz — bu bir eksiklik değil,
    planın kendisi: kanıt gelene kadar para hedefi konmuyor.
    Yield artıya geçtiğinde hedefler buradan TÜRETİLİR.
    """
    out = []
    for satir in AYLIK:
        ay, faz, hedef, kupon = satir[0], satir[1], satir[2], satir[3]
        amac = satir[4] if len(satir) > 4 else ""
        if yield_ > 0 and kupon > 0 and hedef > 0:
            stake = hedef / (kupon * yield_) * guvenlik
            gecerli = True
        else:
            stake, gecerli = 0.0, False
        out.append({
            "ay": ay, "faz": faz, "hedef": hedef, "kupon": kupon,
            "amac": amac, "stake": stake,
            "bankroll": stake * BANKROLL_KATSAYI, "gecerli": gecerli,
            "beklenen_kar": kupon * stake * yield_ if gecerli else 0.0,
        })
    return out


def kendi_testi() -> list[str]:
    hata = []
    if len(AYLIK) != 12:
        hata.append(f"12 ay olmalı, {len(AYLIK)}")
    if not GOREVLER:
        hata.append("görev listesi boş")
    # ⚠️ PLAN ÖLÇÜMLE TUTARLI OLMALI. İlk planın hatası, ölçümle
    # bağlantısı olmayan bir p varsaymasıydı.
    if abs(PLAN_YIELD - (PLAN_P * PLAN_ORAN - 1.0)) > 1e-12:
        hata.append("yield p×o−1 değil")
    if not (YIELD_ALT < PLAN_YIELD < YIELD_UST):
        hata.append("yield aralığı tutarsız")
    if PLAN_YIELD > 0.05:
        hata.append("plan yield'i ölçümün çok üstünde — iddia geri geldi")
    # Kill-switch eşikleri ölçülen p'nin ALTINDA ve birbirine göre
    # doğru sırada olmalı (daha büyük pencere daha dar eşik).
    if not (KS1_ESIK < PLAN_P and KS2_ESIK < PLAN_P):
        hata.append("kill-switch eşiği ölçülen p'nin üstünde")
    if not (KS1_ESIK < KS2_ESIK):
        hata.append("küçük pencerenin eşiği daha gevşek olmalı")
    # ⚠️ Eski eşikler geri gelmesin: %75/%70 ölçülen sınıfta şansa bağlı
    # %41 ve %14 olasılıkla yanıyordu.
    if KS1_ESIK >= 0.75 or KS2_ESIK >= 0.70:
        hata.append("kill-switch eşikleri eski (gürültü üreten) değerlere "
                    "dönmüş")
    # Kanıt gelmeden para hedefi olmamalı
    if any(x[2] != 0 for x in AYLIK):
        hata.append("kanıt gelmeden para hedefi konmuş")
    t = aylik_hesap(PLAN_YIELD)
    if any(x["gecerli"] for x in t):
        hata.append("eksi/sıfır yield'de stake üretildi")
    # Yield artıya geçerse VE hedef konursa stake hesaplanabilmeli
    import copy
    _y = copy.deepcopy(AYLIK)
    try:
        AYLIK[0] = ("Test", "Faz", 10000, 100, "")
        t2 = aylik_hesap(0.05)
        if not t2[0]["gecerli"]:
            hata.append("artı yield + hedefte stake hesaplanmadı")
        bek = 10000 / (100 * 0.05) * GUVENLIK_PAYI
        if abs(t2[0]["stake"] - bek) > 1e-6:
            hata.append("stake formülü yanlış")
    finally:
        AYLIK[:] = _y
    if ILK_PLAN_YIELD <= PLAN_YIELD:
        hata.append("arşivlenen ilk plan yield'i yeni plandan düşük — "
                    "arşiv yanlış")
    return hata


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    h = kendi_testi()
    print("kendi testi:", "TEMİZ" if not h else f"{len(h)} sorun")
    for x in h:
        print("  ", x)
    print(f"\nplan: p=%{PLAN_P*100:.1f} · oran {PLAN_ORAN:.2f} · "
          f"yield {PLAN_YIELD*100:+.2f}% "
          f"({YIELD_ALT*100:+.1f}%…{YIELD_UST*100:+.1f}%)")
    print(f"kill-switch: son {KS1_PENCERE} → %{KS1_ESIK*100:.0f} · "
          f"son {KS2_PENCERE} → %{KS2_ESIK*100:.0f}")
