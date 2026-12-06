"""
KUPON SINIFI ve DEFTER KARNESİ — ölçüm birimi KUPON
=====================================================
Kullanıcı (28.11.2026):
  "Kupon Defteri mantığındaki kuponların tutup tutmadığını, ne oranda
   tuttuğunu yine bir ajan veya takım gibi ölçelim. Tek tek maçları
   merak etmiyorum artık; kupon seviyesinde ölçüyorum, çünkü esas değeri
   yaratan, kupon işlemine 1 adım kala olan sürecin çıktısı."
  "Projeye bağımlı kalmak zorunda değil ama öncelikli ve riski az güçlü
   olanlar işaretlenmeli."

⚠️ ÖLÇÜLDÜ (28.11.2026, defterde n=990 sonuçlanmış kupon):

  ŞEKLE göre        n     isabet   başabaş    fark      ROI
    1 ayak        140      %75,7     %77,7    −2,0p    +%0,4
    2 ayak        324      %51,2     %64,9   −13,6p   −%25,0
    3 ayak        424      %48,3     %61,3   −12,9p   −%23,1
    4 ayak         70      %31,4     %56,2   −24,8p   −%45,4
    5 ayak         26      %26,9     %54,4   −27,4p   −%51,1

  RİSK SINIFINA göre
    az riskli <1,50   380   %77,1    %78,2    −1,1p    −%1,6
    orta 1,50-2,20    555   %35,9    %57,5   −21,6p   −%38,4
    riskli >2,20       55   %27,3    %34,7    −7,4p   −%14,6

RİSK SINIFI ŞEKİLDEN DAHA BELİRLEYİCİ. Az riskli kuponlar kaç ayaklı
olursa olsun başabaşa yakın (1 ayak −%2,0 · 2 ayak −%1,4 · 3 ayak −%1,6);
orta bant hangi şekilde olursa olsun felaket (−%36…−%44).
⚠️ ÖLÇÜM BİRİMİ SUNULAN KUPON. Ajanlar ve tek tek maçlar ALTYAPI;
ölçülen şey kullanıcıya sunulan listenin kendisi — işleme bir adım kala
üretilen çıktı. Bir ajanın karnesi iyi olsa da sunulan kupon kötüyse
ürün kötüdür.

⚠️ BU BİR KÂR VAADİ DEĞİL. Az riskli sınıf da eksi (−%1,6); yalnızca
"en az kaybettiren" sınıf. İşaretleme bunu söyler, "kazandırır" demez.
"""
from __future__ import annotations

import math

# Sınıf sınırları ölçülen kırılmaya göre: 1,50'de ve 2,20'de davranış
# belirgin şekilde değişiyor (yukarıdaki tablo).
AZ_UST = 1.50
ORTA_UST = 2.20

SINIF_AZ = "az riskli"
SINIF_ORTA = "orta riskli"
SINIF_YUKSEK = "yüksek riskli"

# ⚠️ BÜYÜK HARF ELLE YAZILI. Python'un .upper()'ı Türkçe'yi bozar:
# "riskli".upper() → "RISKLI" (noktalı i, büyük harfte İ olmalı).
# Rozet metni ekrana doğrudan çıkıyor; bozuk harf ürünü özensiz
# gösteriyor ve kendi testi bunu yakaladı.
SINIF_ETIKET = {SINIF_AZ: "AZ RİSKLİ", SINIF_ORTA: "ORTA RİSKLİ",
                SINIF_YUKSEK: "YÜKSEK RİSKLİ"}

# Öncelik eşiği: ölçülen en iyi sınıf + modelin kendi güveni.
# Modelin sıralaması ölçümle doğrulandı (söylenen %70+ → ROI −%7,0;
# %40 altı → −%38,3), yani seviye yanlış olsa da SIRALAMA bilgi taşıyor.
ONCELIK_SANS = 0.55


# ⚠️ İLERİ ÖLÇÜM SINIRI — dürüstlük şartı.
# Sınıf sınırları (1,50 · 2,20) BU VERİYE BAKILARAK seçildi. Dolayısıyla
# 28.11.2026 öncesi ölçüm İÇ ÖRNEKLEMDİR: kuralı bulduğun veriyle kuralı
# sınamak, kuralı her zaman iyi gösterir.
# Bu tarihten SONRA üretilen kuponlar ayrı sayılır; gerçek sınav odur.
# Tarih ileri alınırsa (yeni bir kural bulunduğunda) sebebi yazılmalı.
ILERI_TARIH = "2026-11-28"


def donem(uretim_ts: str) -> str:
    """Kupon iç örneklemde mi, ileri ölçümde mi?"""
    t = str(uretim_ts or "")
    return "ileri" if t >= ILERI_TARIH else "ic"


def risk_sinifi(oran: float) -> str:
    o = float(oran or 0)
    if o < AZ_UST:
        return SINIF_AZ
    if o < ORTA_UST:
        return SINIF_ORTA
    return SINIF_YUKSEK


def oncelikli(kupon: dict) -> dict:
    """Bu kupon öne çıkarılmalı mı? {oncelik, sinif, sebep}

    ⚠️ Kural ÖLÇÜMDEN geliyor, sezgiden değil: az riskli sınıf tek
    başına −%1,6 (başabaşa en yakın), modelin yüksek şans dediği
    kuponlar da sınıf içinde daha iyi duruyor. İkisi birden varsa
    işaretlenir.
    """
    oran = float(kupon.get("oran") or 0)
    sans = float(kupon.get("sans") or 0)
    sinif = risk_sinifi(oran)
    if sinif != SINIF_AZ:
        return {"oncelik": False, "sinif": sinif,
                "sebep": f"{sinif} — ölçülen ROI bu sınıfta çok daha kötü"}
    if sans < ONCELIK_SANS:
        return {"oncelik": False, "sinif": sinif,
                "sebep": f"az riskli ama model şansı düşük "
                         f"(%{sans*100:.0f} < %{ONCELIK_SANS*100:.0f})"}
    return {"oncelik": True, "sinif": sinif,
            "sebep": f"az riskli (oran {oran:.2f}) + model şansı "
                     f"%{sans*100:.0f} — ölçülen en az kaybettiren sınıf"}


def _olc(L: list[dict]) -> dict:
    n = len(L)
    if not n:
        return {"n": 0}
    kaz = sum(1 for x in L if x["kaz"])
    p = kaz / n
    roi = sum((x["oran"] - 1 if x["kaz"] else -1.0) for x in L) / n
    # başabaş = kuponun oranının gerektirdiği isabet
    bb = sum(1.0 / x["oran"] for x in L if x["oran"] > 1) / n
    se = math.sqrt(max(p * (1 - p), 1e-9) / n)
    return {"n": n, "kazanan": kaz, "isabet": p, "basabas": bb,
            "fark": p - bb, "z": (p - bb) / se if se else 0.0,
            "roi": roi,
            "ort_oran": sum(x["oran"] for x in L) / n,
            "soylenen": sum(x.get("sans") or 0 for x in L) / n}


# Üretici adları — defterdeki `tip` alanının insan okunur karşılığı.
URETICI_ADI = {
    "saglam": "SAĞLAM · risk tavanlı",
    "master": "MASTER · hedef merdiveni",
    "canli": "CANLI",
    "normal": "NORMAL · emekli (şekil odaklı)",
}


def uretici_ligi(conn) -> list[dict]:
    """Kupon ÜRETİCİLERİNİ ajan gibi sırala: form · açık · isabet · ROI.

    ⚠️ Ölçüm birimi KUPON, ajan değil. Ajanlar altyapı; burada ölçülen
    kullanıcıya SUNULAN listenin kendisi. Bir ajanın karnesi iyi olsa da
    sunulan kupon kötüyse ürün kötüdür.
    """
    r = conn.execute(
        "SELECT tip, oran, sans, durum, uretim_ts FROM ferhan_kupon "
        "WHERE oran > 1 ORDER BY uretim_ts").fetchall()
    g: dict = {}
    for tip, oran, sans, durum, ts in r:
        t = str(tip or "?")
        d = g.setdefault(t, {"kapali": [], "acik": 0, "ileri": []})
        if durum == "acik":
            d["acik"] += 1
        elif durum in ("kazandi", "kaybetti"):
            x = {"oran": float(oran or 0), "sans": float(sans or 0),
                 "kaz": durum == "kazandi"}
            d["kapali"].append(x)
            if donem(ts) == "ileri":
                d["ileri"].append(x)
    out = []
    for t, d in g.items():
        o = _olc(d["kapali"])
        il = _olc(d["ileri"])
        # Form: son 10 sonuç, yeniden eskiye.
        form = "".join("K" if x["kaz"] else "y"
                       for x in reversed(d["kapali"][-10:]))
        out.append({"tip": t, "ad": URETICI_ADI.get(t, t),
                    "acik": d["acik"], "form": form,
                    "ileri_n": il.get("n", 0), "ileri_roi": il.get("roi", 0.0),
                    **o})
    # ⚠️ Sıralama ROI'ye göre ama n=0 olanlar SONA: henüz ölçülmemiş bir
    # üreticiyi "en iyi" diye tepeye koymak yanıltıcı olur.
    out.sort(key=lambda x: (x.get("n", 0) > 0, x.get("roi", 0.0)),
             reverse=True)
    return out


def defter_karnesi(conn) -> dict:
    """Kupon defterini AJAN GİBİ ölç: şekil · risk sınıfı · ikisi birden."""
    r = conn.execute(
        "SELECT ayak, oran, sans, durum, tip, uretim_ts FROM ferhan_kupon "
        "WHERE durum IN ('kazandi','kaybetti') AND oran > 1").fetchall()
    K = [{"ayak": int(x[0] or 0), "oran": float(x[1] or 0),
          "sans": float(x[2] or 0), "kaz": x[3] == "kazandi",
          "tip": str(x[4] or ""), "donem": donem(x[5])} for x in r]
    sekil: dict = {}
    risk: dict = {}
    capraz: dict = {}
    tip: dict = {}
    ileri: dict = {}
    for x in K:
        sekil.setdefault(x["ayak"], []).append(x)
        s = risk_sinifi(x["oran"])
        risk.setdefault(s, []).append(x)
        capraz.setdefault((x["ayak"], s), []).append(x)
        tip.setdefault(x["tip"], []).append(x)
        if x["donem"] == "ileri":
            ileri.setdefault(s, []).append(x)
    return {
        "toplam": _olc(K),
        "sekil": {k: _olc(v) for k, v in sorted(sekil.items())},
        "risk": {k: _olc(v) for k, v in risk.items()},
        "tip": {k: _olc(v) for k, v in tip.items()},
        # İleri ölçüm: kural bulunduktan SONRA üretilenler.
        "ileri": {k: _olc(v) for k, v in ileri.items()},
        "ileri_n": sum(1 for x in K if x["donem"] == "ileri"),
        "ileri_tarih": ILERI_TARIH,
        "capraz": {f"{a} ayak · {s}": _olc(v)
                   for (a, s), v in sorted(capraz.items()) if len(v) >= 15},
    }


def kendi_testi() -> list[str]:
    hata = []
    # 1) Sınır değerleri
    # 0) Türkçe büyük harf: .upper() bozuyor, etiketler elle yazılı
    if SINIF_ETIKET[SINIF_ORTA] != "ORTA RİSKLİ":
        hata.append("sınıf etiketi Türkçe değil")
    if any(x not in SINIF_ETIKET for x in (SINIF_AZ, SINIF_ORTA, SINIF_YUKSEK)):
        hata.append("sınıf etiketi eksik")
    for o, bek in ((1.10, SINIF_AZ), (1.49, SINIF_AZ), (1.50, SINIF_ORTA),
                   (2.19, SINIF_ORTA), (2.20, SINIF_YUKSEK), (9.0, SINIF_YUKSEK)):
        if risk_sinifi(o) != bek:
            hata.append(f"risk_sinifi({o}) = {risk_sinifi(o)} ≠ {bek}")
    # 2) Öncelik: az riskli + yüksek şans
    r = oncelikli({"oran": 1.30, "sans": 0.72})
    if not r["oncelik"]:
        hata.append(f"az riskli + yüksek şans işaretlenmedi: {r}")
    # ⚠️ ORTA BANT ASLA ÖNCELİKLİ OLMAMALI — ölçülen ROI −%38,4.
    # Plan bandı (1,60-2,00) buraya düşüyor; "plan öyle istiyor" diye
    # işaretlemek, ölçümün en net bulgusunu görmezden gelmek olurdu.
    # ⚠️ Orta bant ASLA ★ almamalı: ölçülen ROI −%38,4. Hangi gerekçeyle
    # olursa olsun (hedef bandı, plan, "bu sefer farklı") işaretlemek,
    # ölçümün en net bulgusunun tersini önermek olur.
    for o in (1.60, 1.80, 2.00):
        if oncelikli({"oran": o, "sans": 0.95})["oncelik"]:
            hata.append(f"orta bant ({o}) öncelikli işaretlendi")
    if oncelikli({"oran": 3.0, "sans": 0.99})["oncelik"]:
        hata.append("yüksek riskli öncelikli işaretlendi")
    # 3) Az riskli ama model emin değilse işaretlenmemeli
    if oncelikli({"oran": 1.30, "sans": 0.40})["oncelik"]:
        hata.append("düşük şanslı kupon öncelikli işaretlendi")
    # 4) Sebep metni HER DURUMDA dolu olmalı (boş rozet açıklanamaz)
    for k in ({"oran": 1.3, "sans": 0.8}, {"oran": 1.8, "sans": 0.8},
              {"oran": 1.3, "sans": 0.2}, {}):
        if not oncelikli(k).get("sebep"):
            hata.append(f"sebep boş: {k}")
    # 5) _olc: başabaş ve fark doğru yönde
    L = [{"ayak": 1, "oran": 2.0, "sans": 0.5, "kaz": True}] * 60 + \
        [{"ayak": 1, "oran": 2.0, "sans": 0.5, "kaz": False}] * 40
    o = _olc(L)
    if abs(o["basabas"] - 0.5) > 1e-9:
        hata.append(f"başabaş yanlış: {o['basabas']}")
    if abs(o["isabet"] - 0.60) > 1e-9:
        hata.append(f"isabet yanlış: {o['isabet']}")
    if abs(o["fark"] - 0.10) > 1e-9:
        hata.append("fark isabet−başabaş olmalı")
    if abs(o["roi"] - 0.20) > 1e-9:
        hata.append(f"ROI yanlış: {o['roi']}")
    if _olc([])["n"] != 0:
        hata.append("boş girdide n sıfır değil")
    # 6) ⚠️ İLERİ ÖLÇÜM sınırı: kural bulunmadan ÖNCEKİ kuponlar iç
    #    örneklem sayılmalı. Karışırsa, kuralı bulduğun veriyle kuralı
    #    sınamış olursun ve sonuç her zaman iyi çıkar.
    if donem("2026-11-27T23:59:59") != "ic":
        hata.append("sınır öncesi kupon iç örneklem sayılmadı")
    if donem("2026-11-28T00:00:00") != "ileri":
        hata.append("sınır günü ileri ölçüm sayılmadı")
    if donem("2026-12-05T10:00:00") != "ileri":
        hata.append("sınır sonrası kupon ileri ölçüm sayılmadı")
    if donem(None) != "ic":
        hata.append("tarihi bilinmeyen kupon ileri ölçüme sayıldı — "
                    "bilinmeyen, lehte sayılmamalı")
    return hata


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    h = kendi_testi()
    print("kendi testi:", "TEMİZ" if not h else f"{len(h)} sorun")
    for x in h:
        print("  ", x)
