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

⚠️ YUKARIDAKİ "RİSK SINIFI BELİRLEYİCİ" HÜKMÜ ÇÜRÜDÜ (06.12.2026).
O tablo üretici ile karıştırılmıştı: az riskli sınıfın tamamına yakınını
emekli NORMAL üretmişti, yani sınıfın karnesi aslında o üreticinin
karnesiydi. SAĞLAM aynı sınıfta üretmeye başlayınca ayrıştı —

  AZ RİSKLİ (<1,50), 2 AYAK, aynı şekil aynı bant — KUPON düzeyi:
    NORMAL   n=129   isabet %78,3   başabaş %79,1    −0,8p   z=−0,22
    SAĞLAM   n= 87   isabet %37,9   başabaş %74,3   −36,4p   z=−6,99

⚠️ AMA KUPON DÜZEYİ FARKI ŞİŞİK — üç sebeple, ve hepsi ölçülmeli:
  1. İki ayak ÇARPILIYOR: ayak farkı karesine çıkıyor.
  2. NORMAL aynı bahsi ortalama 3,0 kuponda kullanmış (SAĞLAM 1,1).
     Paylaşılan ayak kuponları POZİTİF korele eder: bir ayak tutunca
     onu taşıyan bütün kuponlar birlikte tutar. NORMAL'in gözlenen
     %78,3'ü, ayak oranlarının çarpımının (%67,9) ÜSTÜNDE — fark tam
     da bu korelasyon.
  3. SAĞLAM'ın günleri kümelenmiş: 28.11 tek başına 22 kupon · %13,6.

AYAK DÜZEYİNDE, TEKİL BAHİS ÜZERİNDEN (dürüst kıyas):
    NORMAL   n=119   isabet %82,4   (%95: 75,5–89,2)
    SAĞLAM   n= 75   isabet %66,7   (%95: 56,0–77,3)
~15,7 puan fark; aralıklar neredeyse değiyor.

SAĞLAM en kötü günü (28.11) ÇIKARILINCA da ayakta kalıyor:
    n=65  isabet %46,2  başabaş %72,6  −26,5p  z=−4,28
(Tek güne/haftaya yaslanan sonuç yok sayılmalı — bu projede geri test
tam o yüzden kırılmıştı.)

Sonuç: kuponu belirleyen ne risk sınıfı ne şekil — AYAK SEÇİMİ. Oran
bandı bir SONUÇ, sebep değil; "1,35'lik kupon" diye tek bir kategori
yok: 1,35'lik tek bahis ile iki ucuz ayağın çarpımı bambaşka iki
bahistir.

Ölçüm birimi bu yüzden ÜRETİCİ ve AYAK olmalı (bkz. uretici_ligi ve
neden_tutmadi); sınıf yalnız etiket.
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


# ----------------------------------------------------------------------
# HİPOTEZ KARNESİ — "oynasaydık" ölçümü ile GERÇEK PARA'yı ayırır
# ----------------------------------------------------------------------
def hipotez_karnesi(conn) -> dict:
    """İki sütun: OYNANMASA DA ölçülen sonuç · GERÇEKTEN oynanan para.

    ⚠️ BU AYRIM ÖLÇÜMÜN BELKEMİĞİ. Kullanıcı (06.12.2026): "ben oynasam
    da oynamasam da bu kuponu oynasaydık tutar mıydı tutmaz mıydı?"
    Defterde 1300+ kapanmış kupon var ama elle oynanmış olarak işaretli
    olan bir elin parmağı kadar. Ölçümü `oynandi`ya bağlamak kanıtı
    binden dörde düşürürdü; para hesabını hepsine yaymak ise hayalî
    muhasebe olurdu. O yüzden iki sayı AYRI hesaplanır, yan yana durur:
      · hipotez — standart bahisle, her kapanmış kupon (ASIL ÖLÇÜM)
      · para    — yalnız oynandi=1 (GERÇEK MUHASEBE)
    """
    H = conn.execute(
        "SELECT oran, sans, durum, tip, uretim_ts FROM ferhan_kupon "
        "WHERE durum IN ('kazandi','kaybetti') AND oran > 1").fetchall()
    hip = [{"oran": float(o or 0), "sans": float(sa or 0),
            "kaz": d == "kazandi", "tip": str(t or ""), "donem": donem(ts)}
           for o, sa, d, t, ts in H]
    P = conn.execute(
        "SELECT COUNT(*), SUM(COALESCE(gercek_bahis, bahis, 0)), "
        "       SUM(COALESCE(donen,0)) FROM ferhan_kupon "
        "WHERE oynandi = 1 AND durum IN ('kazandi','kaybetti','iptal')"
    ).fetchone()
    p_n = int((P[0] if P else 0) or 0)
    p_yatan = float((P[1] if P else 0) or 0)
    p_donen = float((P[2] if P else 0) or 0)
    acik_oynanan = conn.execute(
        "SELECT COUNT(*) FROM ferhan_kupon WHERE oynandi = 1 "
        "AND durum = 'acik'").fetchone()[0]
    return {
        # ASIL ÖLÇÜM — oynanmış olup olmamasına bakmaz
        "hipotez": _olc(hip),
        "hipotez_ileri": _olc([x for x in hip if x["donem"] == "ileri"]),
        # GERÇEK MUHASEBE — yalnız işaretlenmiş kuponlar
        "para": {"n": p_n, "yatan": p_yatan, "donen": p_donen,
                 "kar": p_donen - p_yatan,
                 "roi": ((p_donen - p_yatan) / p_yatan) if p_yatan else 0.0,
                 "acik": int(acik_oynanan or 0)},
        # Oran: ölçülen kupon sayısı / gerçekten oynanan
        "olculen_n": len(hip), "oynanan_n": p_n,
    }


# ----------------------------------------------------------------------
# NEDEN TUTMADI — tek kuponun notu bir hikâye, toplamı bir DERS
# ----------------------------------------------------------------------
def neden_tutmadi(conn, asgari_bahis: int = 20) -> dict:
    # ⚠️ POSTGRESQL UYUMU: FROM içindeki altsorgu TAKMA AD ister (") t")
    # ve HAVING'de SELECT takma adı kullanılamaz (COUNT(*) yazılır).
    # SQLite ikisini de bağışlıyor; aliassız sürüm yerelde çalışıp
    # üretimde patlamıştı.
    """Kuponları BİTİREN ayakları topla: hangi ajan hangi pazarda kırıyor?

    ⚠️ Tek kuponun sonuç notu "şu ayak kaybettirdi" der; bilgi taşır ama
    ders taşımaz. Ders, aynı ayağın kaç kuponu öldürdüğünü görmekte.

    ⚠️ KANIT TEKİL BAHİSTİR, AYAK DEĞİL. Aynı bahis birden çok kuponda
    tekrar eder: defterde 3.244 ayak yalnız 699 tekil bahisten geliyor
    (4,6 kat; bir ajan-pazar çiftinde 12,8 kata kadar). Ayakla saymak
    isabet ORANINI bozmaz ama standart hatayı ~2 kat küçük gösterir, yani
    kanıtlanmamış bir farkı "z=3,8" diye raporlar. Bu yüzden:
      · isabet ve z  → TEKİL BAHİS üzerinden (bir bahis bir gözlem),
      · ayak_n       → o bahsin kaç kupona girdiği (maruziyet),
      · oldurdu      → COUNT(DISTINCT kupon_id) (kupona etkisi).

    ⚠️ KARAR VEREN SAYI `carpan` = isabet × ortalama oran. Kupon EV'si
    ayak çarpanlarının çarpımı olduğu için 1'in altındaki ayak kuponu
    matematiksel olarak aşağı çeker; "isabeti yüksek" olması kurtarmaz.
    1,10'dan alınan %90 isabetli ayağın çarpanı 0,99 — zarar.
    """
    # 1) TEKİL BAHİS düzeyi: bir bahis = bir gözlem.
    tek = conn.execute(
        "SELECT ajan, market, pick, COUNT(*) tekil_n, SUM(kz) kaz, "
        "       AVG(oran) ort_oran FROM ("
        "  SELECT bet_id, MIN(ajan) ajan, MIN(market) market, "
        "         MIN(pick) pick, AVG(oran) oran, "
        "         MAX(CASE WHEN sonuc='won' THEN 1 ELSE 0 END) kz "
        "  FROM ferhan_kupon_ayak WHERE sonuc IN ('won','lost') "
        "  GROUP BY bet_id) t GROUP BY ajan, market, pick").fetchall()
    # 2) AYAK düzeyi: maruziyet ve kupona etkisi.
    mar = conn.execute(
        "SELECT a.ajan, a.market, a.pick, COUNT(*) ayak_n, "
        "       COUNT(DISTINCT a.kupon_id) girdigi, "
        "       COUNT(DISTINCT CASE WHEN a.sonuc = 'lost' "
        "              THEN a.kupon_id END) oldurdu "
        "FROM ferhan_kupon_ayak a "
        "JOIN ferhan_kupon k ON k.kupon_id = a.kupon_id "
        "WHERE a.sonuc IN ('won','lost') "
        "AND k.durum IN ('kazandi','kaybetti') "
        "GROUP BY a.ajan, a.market, a.pick").fetchall()
    M = {(str(a or "?"), str(m or ""), str(p or "")): (int(n or 0),
         int(g or 0), int(o or 0)) for a, m, p, n, g, o in mar}
    satir = []
    for ajan, mkt, pick, tn, kaz, ort in tek:
        anahtar = (str(ajan or "?"), str(mkt or ""), str(pick or ""))
        tn, kaz, ort = int(tn or 0), int(kaz or 0), float(ort or 0)
        if tn < asgari_bahis:
            continue
        ayak_n, girdigi, oldurdu = M.get(anahtar, (0, 0, 0))
        isabet = kaz / tn
        ima = (1.0 / ort) if ort > 0 else 0.0
        # ⚠️ SE tekil bahisten — ayaktan hesaplamak kanıtı şişirirdi.
        se = math.sqrt(max(isabet * (1 - isabet), 1e-9) / tn)
        satir.append({
            "ajan": anahtar[0], "market": anahtar[1], "pick": anahtar[2],
            "tekil_n": tn, "ayak_n": ayak_n, "kazanan": kaz,
            "tekrar": (ayak_n / tn) if tn else 0.0,
            "isabet": isabet, "ort_oran": ort, "ima": ima,
            "fark": isabet - ima, "z": (isabet - ima) / se if se else 0.0,
            "carpan": isabet * ort,
            "girdigi": girdigi, "oldurdu": oldurdu,
            "oldurme_orani": (oldurdu / girdigi) if girdigi else 0.0,
            "yeterli": tn >= 30})
    # En çok kuponu öldüren üstte: düzeltilecek yerin sırası budur.
    satir.sort(key=lambda x: -x["oldurdu"])

    # Kaybeden kuponlar kaç ayaktan gitti? 1 ayakla gidiyorsa "bir adım
    # kalmış" demek değil — çok ayaklı kuponun normal davranışı bu.
    kac = conn.execute(
        "SELECT kirik, COUNT(*) FROM ("
        "  SELECT a.kupon_id, SUM(CASE WHEN a.sonuc='lost' THEN 1 ELSE 0 END)"
        "         AS kirik FROM ferhan_kupon_ayak a "
        "  JOIN ferhan_kupon k ON k.kupon_id = a.kupon_id "
        "  WHERE k.durum = 'kaybetti' GROUP BY a.kupon_id) t "
        "GROUP BY kirik ORDER BY kirik").fetchall()

    # 3) PAZAR düzeyi — ajandan bağımsız: pazar mı bozuk? Yine tekil bahis.
    pz = conn.execute(
        "SELECT market, pick, COUNT(*) tekil_n, SUM(kz) kaz, AVG(oran) ort "
        "FROM (SELECT bet_id, MIN(market) market, MIN(pick) pick, "
        "             AVG(oran) oran, "
        "             MAX(CASE WHEN sonuc='won' THEN 1 ELSE 0 END) kz "
        "      FROM ferhan_kupon_ayak WHERE sonuc IN ('won','lost') "
        "      GROUP BY bet_id) t GROUP BY market, pick "
        "HAVING COUNT(*) >= ?", (asgari_bahis,)).fetchall()
    pol = conn.execute(
        "SELECT a.market, a.pick, COUNT(DISTINCT CASE WHEN a.sonuc='lost' "
        "       THEN a.kupon_id END) FROM ferhan_kupon_ayak a "
        "JOIN ferhan_kupon k ON k.kupon_id = a.kupon_id "
        "WHERE a.sonuc IN ('won','lost') "
        "AND k.durum IN ('kazandi','kaybetti') "
        "GROUP BY a.market, a.pick").fetchall()
    O = {(str(m or ""), str(p or "")): int(o or 0) for m, p, o in pol}
    pazar = []
    for mkt, pick, tn, kaz, ort in pz:
        tn, kaz, ort = int(tn or 0), int(kaz or 0), float(ort or 0)
        isabet = kaz / tn if tn else 0.0
        se = math.sqrt(max(isabet * (1 - isabet), 1e-9) / tn) if tn else 0.0
        ima = (1.0 / ort) if ort > 0 else 0.0
        pazar.append({"market": str(mkt or ""), "pick": str(pick or ""),
                      "tekil_n": tn, "isabet": isabet, "ort_oran": ort,
                      "ima": ima, "fark": isabet - ima,
                      "z": (isabet - ima) / se if se else 0.0,
                      "carpan": isabet * ort,
                      "oldurdu": O.get((str(mkt or ""), str(pick or "")), 0)})
    pazar.sort(key=lambda x: x["carpan"])
    return {"ayak": satir, "pazar": pazar,
            "kirik_dagilimi": [{"kirik": int(a or 0), "kupon": int(b or 0)}
                               for a, b in kac]}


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

    # ══════════════════════════════════════════════════════════════════
    # NEDEN TUTMADI · KANIT TEKİL BAHİSTİR
    # ══════════════════════════════════════════════════════════════════
    # ⚠️ BU TESTİN SEBEBİ: ölçüm ilk yazıldığında ayak sayıyordu. Aynı
    # bahis birçok kuponda tekrar ettiği için kanıt 4,6 kat (bir çiftte
    # 12,8 kat) şişti ve kanıtlanmamış bir fark z=−3,8 diye raporlandı.
    # Kurgu: TEK bir bahis (B1, kaybetti) ÜÇ ayrı kupona giriyor,
    # bir bahis daha (B2, tuttu) bir kupona. Doğru sayım:
    #   tekil n = 2 · isabet %50 · ayak_n = 4 · öldürdüğü kupon = 3
    import sqlite3
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE ferhan_kupon (kupon_id TEXT, durum TEXT, "
              "oran REAL, sans REAL, tip TEXT, uretim_ts TEXT, "
              "oynandi INTEGER, bahis REAL, gercek_bahis REAL, donen REAL)")
    c.execute("CREATE TABLE ferhan_kupon_ayak (kupon_id TEXT, sira INTEGER, "
              "bet_id TEXT, ajan TEXT, market TEXT, pick TEXT, oran REAL, "
              "sonuc TEXT)")
    for i, (kid, durum) in enumerate(
            (("k1", "kaybetti"), ("k2", "kaybetti"), ("k3", "kaybetti"),
             ("k4", "kazandi"))):
        c.execute("INSERT INTO ferhan_kupon VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (kid, durum, 2.0, 0.5, "t", "2026-12-01", None, 100.0,
                   None, 0.0 if durum == "kaybetti" else 200.0))
    # B1 üç kuponda (hepsi kaybetti), B2 bir kuponda (kazandı)
    for kid in ("k1", "k2", "k3"):
        c.execute("INSERT INTO ferhan_kupon_ayak VALUES "
                  "(?,0,'B1','A','1X2','1',2.0,'lost')", (kid,))
    c.execute("INSERT INTO ferhan_kupon_ayak VALUES "
              "('k4',0,'B2','A','1X2','1',2.0,'won')")
    c.commit()
    nt = neden_tutmadi(c, asgari_bahis=1)
    sat = [x for x in nt["ayak"] if x["market"] == "1X2"]
    if not sat:
        hata.append("neden_tutmadi satır üretmedi")
    else:
        x = sat[0]
        if x["tekil_n"] != 2:
            hata.append(f"KANIT ŞİŞTİ: tekil_n 2 olmalı, {x['tekil_n']} "
                        f"(ayakla sayılmış olabilir)")
        if x["ayak_n"] != 4:
            hata.append(f"ayak_n 4 olmalı, {x['ayak_n']}")
        if abs(x["isabet"] - 0.5) > 1e-9:
            hata.append(f"isabet tekil bahisten %50 olmalı, {x['isabet']}")
        if x["oldurdu"] != 3:
            hata.append(f"öldürdüğü kupon 3 olmalı, {x['oldurdu']}")
        # çarpan = isabet × ortalama oran = 0,5 × 2,0 = 1,0
        if abs(x["carpan"] - 1.0) > 1e-9:
            hata.append(f"çarpan 1,0 olmalı, {x['carpan']}")

    # ══════════════════════════════════════════════════════════════════
    # HİPOTEZ ile GERÇEK PARA AYRI KALMALI
    # ══════════════════════════════════════════════════════════════════
    # ⚠️ Ölçümü `oynandi`ya bağlamak kanıtı binden dörde düşürür.
    # Kurgu: 4 kapanmış kupon, HİÇBİRİ oynanmış değil.
    hk = hipotez_karnesi(c)
    if hk["hipotez"]["n"] != 4:
        hata.append(f"hipotez oynanmayan kuponları saymalı (4), "
                    f"{hk['hipotez']['n']} — ölçüm işarete bağlanmış")
    if hk["para"]["n"] != 0:
        hata.append(f"gerçek para 0 kupon saymalı, {hk['para']['n']}")
    if abs(hk["hipotez"]["isabet"] - 0.25) > 1e-9:
        hata.append(f"hipotez isabeti %25 olmalı, {hk['hipotez']['isabet']}")
    # Bir kuponu OYNANDI işaretle: hipotez DEĞİŞMEMELİ, para değişmeli.
    c.execute("UPDATE ferhan_kupon SET oynandi = 1, gercek_bahis = 50 "
              "WHERE kupon_id = 'k4'")
    c.commit()
    hk2 = hipotez_karnesi(c)
    if hk2["hipotez"]["n"] != hk["hipotez"]["n"]:
        hata.append("işaretleme hipotez ölçümünü değiştirdi — iki ölçü "
                    "birbirinden bağımsız olmalı")
    if hk2["para"]["n"] != 1:
        hata.append(f"gerçek para 1 kupon saymalı, {hk2['para']['n']}")
    # k4 kazandı: 50 TL yatırıldı, defterde dönen 200 yazılı → ROI +300%
    if abs(hk2["para"]["yatan"] - 50.0) > 1e-6:
        hata.append(f"gerçek yatan 50 olmalı, {hk2['para']['yatan']}")
    c.close()
    return hata


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    h = kendi_testi()
    print("kendi testi:", "TEMİZ" if not h else f"{len(h)} sorun")
    for x in h:
        print("  ", x)
