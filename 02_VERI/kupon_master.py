"""
KUPON MASTER — hedef orana kilitlenmiş kupon kurucu
=====================================================
Kullanıcı kararı (15.11.2026): *"Az oranlı çok maçlı kuponlarda eğer
amacım 1.6 ise bu ajanların maçlarını tek kupon yapıp istediğim oranla
isabeti oluşturabiliyorum. Karma ajanlardan veya ajanın kendi
tutarlılığıyla kupon isabet ve kazancının hedefine kitlenmeli."*

Bu modül bir AJAN DEĞİL, ajanların ÜSTÜNDE bir katman. Yeni seçim
üretmez; sahadaki ajanların açık pozisyonlarından, verilen hedef orana
oturan EN YÜKSEK İSABETLİ kombinasyonu kurar.

ÜÇ OLASILIK, HEP BİRLİKTE
--------------------------
Her kupon için üç sayı hesaplanır ve üçü de saklanır:

    sans_piyasa  piyasanın MARJSIZ olasılığı — beceri varsayımı YOK
    sans_ajan    + ajanın ölçülmüş kalibrasyon sapması (kenar)
    sans_alt     + o sapmanın %95 ALT sınırı (muhafazakâr)

Aradaki fark, ajanın İDDİASIDIR. Üçünü birlikte saklamak şunu sağlar:
50 gün sonra hangisinin doğru çıktığını ölçebiliriz. Tek sayı yazsaydık
bunu bir daha asla bilemezdik.

⚠️ KONTROL ÇİZGİLERİ KUPONA GİRMEZ
JOKER'ler ajan değil, ölçü aletidir. Kupona konursa iki şey birden
bozulur: rastgele seçime para yatırılır ve JOKER ölçü aleti olmaktan
çıkar. Ölçüldü (15.11.2026): kontrol çizgileri serbest bırakılınca
optimizasyon neredeyse HER kombinasyonda SARI JOKER'i seçti — çünkü
kısa oranlı yüksek isabetli her ayak p×o hesabında iyi görünür.
Seçilen şey beceri değil, ORAN ŞEKLİYDİ.

⚠️ PAS GEÇMEZ
Kullanıcı şartı: *"Riski ölçebiliyorsak her gün çıkarabilmeli."*
KPI'yi karşılayan kombinasyon yoksa en iyisi yine gösterilir, yalnız
`kpi=False` ve risk etiketiyle. Disiplin saklamakta değil, doğru
etiketlemekte.
"""
from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import kalibrasyon as KB  # noqa: E402
import kupon_orkestra as KO  # noqa: E402

# ── HEDEF ve KPI (kullanıcı kararı 15.11.2026) ───────────────────────
# "Hedef plandan biraz daha üstte bir başarı KPI olsun, emniyet payı
# koyalım, standart yükselsin — indirmek ok olur."
# Proje planının bandı 1,60–2,00. Taban yerine 1,80 hedefleniyor.
HEDEF_ORAN = 1.80
# 1,80'de başabaş %55,6. KPI onun 5,5 puan üstü → 1 TL karşılığı ≥ 1,10.
KPI_EV = 1.10
# Hedefin bu kadar üstüne kadar kabul (1,80–2,16)
ORAN_TAVAN_KAT = 1.20
# Bir ajan en çok bu kadar kuponda görünebilir — tek ajana yığılmayı
# engeller. Ölçüldü: kontrolsüz bırakılınca ERKENKUŞ HER kombinasyonda
# çıkıyordu; liste çeşitli görünüp aslında tek bahse dönüşür.
AJAN_TAVAN = 2
# ⚠️ TEK KUPON İÇİNDE aynı ajandan en çok bu kadar ayak. AJAN_TAVAN
# kuponlar ARASI sayıyor, bu kupon İÇİNİ sayar — ikisi ayrı sorun.
# Ölçüldü (15.11.2026): sınırsızken en iyi kupon 4 ayağın DÖRDÜNÜ de
# EŞİK'ten aldı ve şansı %28,1'den %56,1'e çıktı. O 28 puan tek ajanın
# n=38'lik iddiasının dört kez çarpılmasıydı; ajan yanılıyorsa kupon
# dört kat yanılır.
KUPON_ICI_AJAN_TAVAN = 2
# ⚠️ TAKIM KARMASI — çarpım kuralı ayakların BAĞIMSIZ olmasını varsayar.
# Aynı takımın ajanları aynı motoru/sinyali paylaşıyor; seçimleri
# korelasyonlu olabilir ve o zaman çarpım fazla iyimser olur (kupon
# söylediğinden az tutar). Ayrı takımlardan ayak almak varsayımı korur.
KUPON_ICI_TAKIM_TAVAN = 2
# ⚠️ TEKLİ KUPON YOK. Kullanıcı kararı: "tekli maçlar var, eksiklik var".
# Tek ayak zaten bir bahistir; hedefe yönelik montaj değildir.
# (Defterde tek ayakla 1,79'a çıkan 12 kupon +%20,8 getirmişti — ama
#  n=12, ve aynı fiyat bandı bahis düzeyinde n=707'de −10,0p / z=−5,45.
#  12 gözlemi 707'ye tercih etmek ölçümü değil, umudu takip etmek olurdu.)
ASGARI_AYAK = 2
# 4 → 6: ölçülen EN İYİ yol 5 ayak × 1,12. MAKS_AYAK=4 iken 1,12^4=1,57
# ve hedefe hiç ulaşılamıyordu; üretici mecburen daha pahalı (daha kötü
# ölçülen) ayaklara kayıyordu.
MAKS_AYAK = 6

# Hedef merdiveni — planın bandı 1,60-2,00. Kullanıcı: "alternatifli
# olabilir". Her hedef için ayrı alternatifler üretilir.
HEDEF_MERDIVENI = (1.60, 1.80, 2.00)

# ⚠️ AZ RİSKLİ MERDİVEN (28.11.2026) — ölçüm bunu söyledi.
# Sunulan kuponlar KUPON düzeyinde ölçüldüğünde (n=990):
#     az riskli <1,50   n=380 · ROI −%1,6  (başabaştan ayırt edilemiyor)
#     orta 1,50-2,20    n=555 · ROI −%38,4
#     yüksek >2,20      n= 55 · ROI −%14,6
# Yukarıdaki HEDEF_MERDIVENI'nin üç basamağı da ORTA banda düşüyor:
# master'ın 545 kuponunun SIFIRI az riskli, 541'i orta bantta.
# Yani ürün, çalışan tek sınıfın dışında üretim yapıyordu.
# Bu merdiven onu az riskli banda taşır. Eskisi EMEKLİ EDİLMEDİ —
# ikisi yan yana koşup ölçülecek (portföy mantığı · açık sistem).
HEDEF_MERDIVENI_SAGLAM = (1.25, 1.35, 1.45)

# Kombinasyon havuzu — en olası (en ucuz) N ayak.
# 14 → 18: ölçüldü, 14'te hedef 2,00'ye oturan 630 kombinasyon vardı ama
# AJAN_TAVAN ve KUPON_ICI_AJAN_TAVAN hızla tükeniyor ve merdivenin üst
# basamağı tek kuponda kalıyordu. 18'de 3.169 kombinasyon çıkıyor; maliyet
# 0,05 sn → 0,22 sn. Tavanlara DOKUNULMADI: onlar yoğunlaşma koruması,
# darlığın sebebi havuzdu.
HAVUZ_BOYU = 18


def _takim(pid: str) -> str:
    """Ajanın takımı. Bilinmiyorsa ajanın KENDİSİ takım sayılır —
    bilinmeyeni 'hepsi aynı takım' saymak kuponu gereksiz kısıtlar,
    'hepsi ayrı' saymak ise karma şartını sessizce devre dışı bırakırdı.
    """
    try:
        import agents as _A
        p = _A.PROFILES.get(str(pid))
        if p:
            return str(p.get("takim") or "mavi")
    except Exception:
        pass
    return str(pid)


def _kontrol_mu(pid: str) -> bool:
    """JOKER = kontrol çizgisi. Ajan değil, ölçü aleti."""
    return "JOKER" in str(pid or "").upper()


def ayak_olasiliklari(aday: dict, karne: dict, tablo: dict = None) -> dict:
    """Bir ayağın üç olasılığı: piyasa · ajan · alt sınır.

    ⚠️ İKİ FARKLI TABAN — karıştırılırsa marj İKİ KEZ düşülür.
    İlk yazımda bu hata yapıldı ve EŞİK'in şansı %84,2 yerine %72,5
    çıktı (11,7 puan eksik), bütün kuponların EV'si 0,4-0,6'ya indi.

    piyasa : (1/oran) / ima_toplamı
        Beceri varsayımı yok. Marjı burada DÜŞMEK zorundayız, çünkü
        ham 1/oran olasılık değil, marj içerir.

    ajan   : 1/oran + kenar
        kasa'nın kenarı `isabet − 1/ort_oran` ile, yani HAM fiyata göre
        ölçülüyor — marjı zaten İÇİNDE taşıyor. Üstüne bir de marj
        düzeltmesi yapmak çift sayımdır. (kupon_orkestra'da aynı kural
        doğru yazılıydı; burada bozulmuştu.)

    ⚠️ 28.11.2026 — TABAN DEĞİŞTİ. Yukarıdaki "1/oran + kenar" kuralı
    ölçümle çürüdü (defter n=453):
        master  söylenen %48,2 → gerçek %35,3   (−12,9 puan)
        normal  söylenen %53,6 → gerçek %66,4   (+12,8 puan)
    Master TEK BAŞINA ters yönde sapıyordu. Birleştirme sağlamdı
    (gerçek %35,3 ≈ bağımsız ayaktan beklenen %37,5); bozuk olan tabandı:
    ayağın fiyatını YENECEĞİ varsayılıyordu, oysa master ayakları fiyatın
    9,3 puan GERİSİNDE (isabet %72,0 · ham ima %81,3).

    Yeni taban: aynı FİYAT BANDINDA ölçülen gerçekleşme oranı
    (`kalibrasyon.taban`). O sayı marjı da, ajanların toplu becerisini de
    zaten içinde taşır — üstüne kenar EKLENMEZ.

    Ajanın kendi kenarı otomatik uygulanmıyor: bir ajan ancak KENDİ
    bandının ölçülen oranını anlamlı şekilde geçtiğini gösterirse kenar
    hak eder. 28.11.2026 itibarıyla hiçbiri geçmiyor.
    """
    o = float(aday["oran"])
    ham = 1.0 / o
    ima = float(aday.get("ima") or KO.VARSAYILAN_IMA)
    piyasa = ham / max(ima, 1.0)
    n = int(karne.get("n") or 0)
    yeterli = bool(karne.get("yeterli"))
    t = KB.taban(o, tablo or {}, ima)

    def kirp(x):
        return min(0.99, max(0.01, x))
    # alt sınır: ölçülen bandın binom alt sınırı (1,96 SE). Ölçüm yoksa
    # tabanın kendisi — uydurma bir "temkinli" sayı üretilmez.
    if t["kaynak"] == "olcum" and t["n"] > 0:
        se = (t["p"] * (1 - t["p"]) / t["n"]) ** 0.5
        alt = t["p"] - 1.96 * se
    else:
        alt = t["p"]
    return {"piyasa": kirp(piyasa),
            "ajan": kirp(t["p"]),
            "alt": kirp(alt),
            "n": n, "yeterli": yeterli,
            "taban": t["kaynak"], "taban_n": t["n"]}


def _etiket(ayaklar: list[dict]) -> str:
    """Kuponun kanıt gücü — en zayıf halkaya göre."""
    if not ayaklar:
        return "boş"
    if all(a["_p"]["yeterli"] for a in ayaklar):
        return "kanıtlı"
    if any(a["_p"]["yeterli"] for a in ayaklar):
        return "zayıf kanıt"
    return "deneysel"


def kupon_degerlendir(ayaklar: list[dict]) -> dict:
    oran = 1.0
    sp = sa = sl = 1.0
    for a in ayaklar:
        oran *= float(a["oran"])
        sp *= a["_p"]["piyasa"]
        sa *= a["_p"]["ajan"]
        sl *= a["_p"]["alt"]
    return {
        "ayak": len(ayaklar), "oran": oran,
        "sans_piyasa": sp, "sans_ajan": sa, "sans_alt": sl,
        "ev_piyasa": sp * oran, "ev_ajan": sa * oran, "ev_alt": sl * oran,
        "kpi": (sa * oran) >= KPI_EV,
        "etiket": _etiket(ayaklar),
        "ayaklar": ayaklar,
    }


def uret(adaylar: list[dict], karneler: dict, hedef: float = None,
         en_cok: int = 6, rastgele: bool = False,
         maks_ayak: int = None, bant_tablosu: dict = None,
         havuz_boyu: int = None, ajan_tavan: int = None,
         kupon_ici_tavan: int = None, oran_tavan_kat: float = None
         ) -> list[dict]:
    """Hedef orana oturan kombinasyonlar — en yüksek ajan şansından sırayla.

    PAS GEÇMEZ: KPI'yi karşılayan yoksa en iyi adaylar yine döner,
    `kpi=False` ile.

    `rastgele=True` → KONTROL İKİZİ. Aynı havuzdan, aynı hedef orana
    oturan kombinasyonlardan RASTGELE seçer. Asıl soru "Kupon Master kâr
    etti mi" değil, **"akıllı montaj herhangi bir montajdan iyi mi?"**
    1,80'e oturan onlarca kombinasyon var; seçimin değeri ancak rastgele
    ikize karşı ölçülür.
    """
    # ⚠️ SINIRLAR PARAMETRE — ama varsayilanlari DEGISMEDI. Bunlar
    # olculmus bir yogunlasma sorunu icin konmustu (tek bahis 34 kupona
    # girmisti). Gevsetmek bir DENEY: KUPON_GENIS_V1 kendi degerleriyle
    # kosar, Master dar kalir, ikisi yan yana olculur.
    hedef = float(hedef or HEDEF_ORAN)
    _tavan_kat = float(oran_tavan_kat or ORAN_TAVAN_KAT)
    _havuz = int(havuz_boyu or HAVUZ_BOYU)
    _ajan_tavan = int(ajan_tavan or AJAN_TAVAN)
    _ici_tavan = int(kupon_ici_tavan or KUPON_ICI_AJAN_TAVAN)
    tavan = hedef * _tavan_kat
    zengin = []
    for a in adaylar:
        pid = a.get("ajan")
        if _kontrol_mu(pid):
            continue                      # kontrol çizgisi kupona girmez
        o = float(a.get("oran") or 0)
        if o <= 1.01:
            continue
        k = karneler.get(pid) or {}
        zengin.append({**a, "oran": o,
                       "_p": ayak_olasiliklari(a, k, bant_tablosu)})
    if not zengin:
        return []
    # ⚠️ EV'YE GÖRE SIRALA, olasılığa göre DEĞİL.
    # Kupon EV'si çarpanlara ayrılıyor: EV+1 = Π(pᵢ·oᵢ). Dolayısıyla
    # bir ayağın değeri olasılığı değil, p·o çarpanıdır.
    # Ölçülen çarpanlar: 1,10→0,940 · 1,20→0,870 · 1,30→0,861 ·
    # 1,40→0,928 · 1,80→0,978 · 2,00→0,704.
    # Olasılığa göre sıralamak tam da EN KÖTÜ çarpanları (1,20 ve 1,30)
    # öne getiriyordu: ucuz oldukları için olasılıkları yüksek, ama
    # fiyatları o olasılığı ödemiyor.
    zengin.sort(key=lambda x: -(x["_p"]["ajan"] * x["oran"]))
    havuz = zengin[:_havuz]

    bulunan = []
    # Canlıda ayak sayısı DÜŞÜK tutulur: fiyat kayması her ayakta
    # birikiyor ve canlı fiyat saniyede değişiyor.
    _mak = int(maks_ayak or MAKS_AYAK)
    for k in range(ASGARI_AYAK, _mak + 1):
        for c in itertools.combinations(havuz, k):
            if len({x.get("mac_id") for x in c}) != k:
                continue              # aynı maçtan iki ayak olmaz
            from collections import Counter as _C
            if max(_C(x.get("ajan") for x in c).values()) > _ici_tavan:
                continue              # tek ajanın iddiası katlanmasın
            # Takım karması: aynı takımdan en çok KUPON_ICI_TAKIM_TAVAN
            # ayak. Bağımsızlık varsayımını korur.
            _tk = [_takim(x.get("ajan")) for x in c]
            if max(_C(_tk).values()) > KUPON_ICI_TAKIM_TAVAN:
                continue
            o = 1.0
            for x in c:
                o *= float(x["oran"])
            if not (hedef <= o <= tavan):
                continue
            _k = kupon_degerlendir(list(c))
            # Hangi hedefe oturduğu kuponla birlikte taşınır: merdiven
            # kullanıldığında defterde "hedef 1,80" yazıp 1,60'a oturan
            # kupon göstermek gerekçeyi yalan yapardı.
            _k["hedef"] = hedef
            bulunan.append(_k)
    if not bulunan:
        return []
    if rastgele:
        import random as _r
        _r.shuffle(bulunan)
    else:
        # ⚠️ Kuponlar da EV'ye göre sıralanır. Şansa göre sıralamak, aynı
        # hedefte daha çok ayaklı (daha düşük EV'li) kuponu öne koyar.
        bulunan.sort(key=lambda x: -x["ev_ajan"])
    # Tek ajana yığılmayı engelle
    from collections import defaultdict
    sayac: dict = defaultdict(int)
    out = []
    for x in bulunan:
        pidler = [a.get("ajan") for a in x["ayaklar"]]
        if any(sayac[p] >= _ajan_tavan for p in pidler):
            continue
        for p in pidler:
            sayac[p] += 1
        out.append(x)
        if len(out) >= en_cok:
            break
    return out


def az_riskli_kuponlar(adaylar: list[dict], karneler: dict,
                       bant_tablosu: dict = None, en_cok: int = 6,
                       alt: float = None, ust: float = None,
                       maks_ayak: int = None) -> list[dict]:
    """HEDEF YOK — RİSK TAVANI var.

    ⚠️ Kullanıcı (28.11.2026): "1,80'e ulaşmak zorunda değiliz! İsabeti
    artırıp daha az riskli hale getirmeye çalışıyoruz."

    Hedef orana oturtmaya çalışmak iki şeyi birden bozuyordu:
      · hedefi tutturmak için ayak ekleniyor, her ayak kendi (p·o)
        çarpanını getiriyor ve hepsi 1'in altında olduğu için EV düşüyor;
      · ORAN_TAVAN_KAT (1,20) yüzünden "az riskli" merdiven bile kendi
        bandının dışına taşıyordu (hedef 1,45 → tavan 1,74; üretilen
        kuponlar 1,61-1,69 çıkıyordu, yani ORTA riskli).

    Burada hedef yok: kupon oranı [alt, ust) aralığında kalmak ZORUNDA,
    aralığın içinde EV'si en yüksek kuponlar seçilir. Ayak sayısı
    sonuçtur, amaç değil.
    """
    import itertools
    from collections import Counter as _C
    from collections import defaultdict

    try:
        import kupon_sinif as _KS
        _ust = float(ust or _KS.AZ_UST)
    except Exception:
        _ust = float(ust or 1.50)
    # Alt sınır: çok düşük oran ödeme üretmez; 1,10 altı kupon kurmak
    # parayı bağlayıp karşılığında neredeyse hiçbir şey ödemez.
    _alt = float(alt or 1.15)
    _mak = int(maks_ayak or MAKS_AYAK)

    zengin = []
    for a in adaylar:
        pid = a.get("ajan")
        if _kontrol_mu(pid):
            continue
        o = float(a.get("oran") or 0)
        if o <= 1.01:
            continue
        k = karneler.get(pid) or {}
        zengin.append({**a, "oran": o,
                       "_p": ayak_olasiliklari(a, k, bant_tablosu)})
    if not zengin:
        return []
    # EV çarpanına göre sırala (bkz. uret): ayağın değeri olasılığı
    # değil, p·o çarpanıdır.
    zengin.sort(key=lambda x: -(x["_p"]["ajan"] * x["oran"]))
    havuz = zengin[:HAVUZ_BOYU]

    bulunan = []
    for k in range(ASGARI_AYAK, _mak + 1):
        for c in itertools.combinations(havuz, k):
            if len({x.get("mac_id") for x in c}) != k:
                continue
            if max(_C(x.get("ajan") for x in c).values()) > KUPON_ICI_AJAN_TAVAN:
                continue
            if max(_C(_takim(x.get("ajan")) for x in c).values()) >                     KUPON_ICI_TAKIM_TAVAN:
                continue
            o = 1.0
            for x in c:
                o *= float(x["oran"])
            if not (_alt <= o < _ust):
                continue
            _k = kupon_degerlendir(list(c))
            _k["hedef"] = 0.0          # hedef yok: risk tavanı var
            bulunan.append(_k)
    if not bulunan:
        return []
    bulunan.sort(key=lambda x: -x["ev_ajan"])
    sayac = defaultdict(int)
    out = []
    for x in bulunan:
        pidler = [a.get("ajan") for a in x["ayaklar"]]
        if any(sayac[p] >= AJAN_TAVAN for p in pidler):
            continue
        for p in pidler:
            sayac[p] += 1
        out.append(x)
        if len(out) >= en_cok:
            break
    return out


def hedef_merdiveni(adaylar: list[dict], karneler: dict,
                    hedefler=HEDEF_MERDIVENI, her_hedef: int = 3,
                    rastgele: bool = False,
                    maks_ayak: int = None,
                    bant_tablosu: dict = None,
                    sinirlar: dict = None) -> list[dict]:
    """Her hedef orana oturan ALTERNATİFLER — kullanıcı isteği.

    Şekil (1'li/2'li/3'lü) değil HEDEF sürücü: "1,80 istiyorum" denince
    kaç ayak gerekiyorsa o kadar ayak kurulur. Aynı hedefe birden çok
    alternatif çıkar; hangisinin oynanacağı kullanıcının kararı.

    ⚠️ Aynı ayak farklı hedeflerde tekrar edebilir ve bu SAHTE ÇEŞİTLİLİK
    üretir: üç alternatif aynı maça bağlıysa maç kaybedince üçü birden
    gider. Ayak bazında tavan konuyor.
    """
    from collections import defaultdict
    out: list[dict] = []
    ayak_sayac: dict = defaultdict(int)
    for h in hedefler:
        kup = uret(adaylar, karneler, hedef=float(h),
                   en_cok=her_hedef * 3, rastgele=rastgele,
                   maks_ayak=maks_ayak, bant_tablosu=bant_tablosu,
                   **(sinirlar or {}))
        alinan = 0
        for x in kup:
            kimlik = [str(a.get("bet_id") or a.get("mac_id")) for a in x["ayaklar"]]
            if any(ayak_sayac[i] >= 2 for i in kimlik):
                continue
            for i in kimlik:
                ayak_sayac[i] += 1
            out.append(x)
            alinan += 1
            if alinan >= her_hedef:
                break
    return out


def gunun_kuponlari(conn=None, hedef: float = None, en_cok: int = 6) -> dict:
    """Günün kuponları + neden o kadar çıktığının açıklaması."""
    import db
    kapat = conn is None
    conn = conn or db.connect()
    try:
        karne = KO.karne_haritasi(conn)
        aday = KO.gunun_adaylari(conn)
        bant = KB.bant_tablosu(conn)
    finally:
        if kapat:
            conn.close()
    oynanabilir = [a for a in aday if not _kontrol_mu(a.get("ajan"))]
    kup = uret(oynanabilir, karne, hedef, en_cok, bant_tablosu=bant)
    return {
        "kuponlar": kup,
        "hedef": float(hedef or HEDEF_ORAN),
        "kpi_ev": KPI_EV,
        "aday": len(aday),
        "oynanabilir_aday": len(oynanabilir),
        "kontrol_elendi": len(aday) - len(oynanabilir),
        "kpi_gecen": sum(1 for x in kup if x["kpi"]),
    }


def defter_bicimi(k: dict, bulgular: list[dict] | None = None) -> dict:
    """Kupon Master çıktısını ferhan_kupon defterinin biçimine çevir.

    Defterin alan adları kupon_orkestra'dan geliyor; Master üç olasılık
    tutuyor. Eşleme AÇIK yazıldı ki hangi sayının deftere girdiği
    belirsiz kalmasın:
        sans        ← sans_ajan     (ajanın iddiası — KPI bunun üzerinden)
        fiyat_sansi ← sans_piyasa   (beceri varsayımsız taban)
        bek_getiri  ← ev_ajan
    `sans_alt` deftere ayrı sütun olarak GİRMİYOR; gerekçe metnine
    yazılıyor, çünkü defter şeması tek bir şans alanı tutuyor ve
    muhafazakâr sayıyı oraya koymak KPI'yi sessizce değiştirirdi.
    """
    g = [f"MONTAJ · hedef {float(k.get('hedef') or HEDEF_ORAN):.2f} · "
         f"{k['ayak']} ayak · "
         f"oran {k['oran']:.2f}",
         f"şans %{k['sans_ajan']*100:.1f} (piyasa %{k['sans_piyasa']*100:.1f}"
         f" · muhafazakâr %{k['sans_alt']*100:.1f})",
         f"1 TL karşılığı {k['ev_ajan']:.3f} · KPI "
         f"{'GEÇTİ' if k['kpi'] else 'geçmedi'} (eşik {KPI_EV:.2f}) · "
         f"kanıt: {k['etiket']}"]
    for a in k["ayaklar"]:
        p = a["_p"]
        g.append(f"  · {str(a.get('ajan','')).split('_')[0]} "
                 f"{a.get('market')}/{a.get('pick')} @{a['oran']:.2f} → "
                 f"%{p['ajan']*100:.1f} (piyasa %{p['piyasa']*100:.1f}, "
                 f"n={p['n']})")
    for b in (bulgular or []):
        g.append(f"  [{b['seviye']}] {b['mesaj']}")
    return {
        "ayak": k["ayak"], "oran": k["oran"],
        "sans": k["sans_ajan"], "fiyat_sansi": k["sans_piyasa"],
        "bek_getiri": k["ev_ajan"],
        "gerekce_ek": chr(10).join(g),
        "ayaklar": [{"bet_id": a.get("bet_id"), "mac_id": a.get("mac_id"),
                     "ajan": a.get("ajan"), "ev": a.get("ev"),
                     "dep": a.get("dep"), "market": a.get("market"),
                     "pick": a.get("pick"), "oran": a.get("oran"),
                     "p": a["_p"]["ajan"], "p_piyasa": a["_p"]["piyasa"],
                     "kenar": a["_p"]["ajan"] - a["_p"]["piyasa"],
                     "kanit": a["_p"]["yeterli"],
                     # ⚠️ OLASILIK NEREDEN GELDİ. Bu iki alan olmadan
                     # gerekçe metni kaynağı bilemiyordu ve eski formülü
                     # ("1/oran + kenar") anlatıyordu — hesap yeni taban
                     # ile yapılırken açıklama eskiyi yazmak, journal'ı
                     # okuyan herkesi yanıltır.
                     "taban": a["_p"].get("taban"),
                     "taban_n": a["_p"].get("taban_n"),
                     "ima": a.get("ima"), "kickoff": a.get("kickoff")}
                    for a in k["ayaklar"]],
    }


def kendi_testi() -> list[str]:
    hata = []

    def ay(pid, oran, mac, kenar=0.0, kenar_alt=None, yeterli=True, ima=1.17):
        return ({"ajan": pid, "oran": oran, "mac_id": mac, "ima": ima,
                 "market": "1X2", "pick": "1", "bet_id": str(mac)},
                {"n": 100, "yeterli": yeterli, "kenar": kenar,
                 "kenar_alt": kenar if kenar_alt is None else kenar_alt})

    # 1) Kontrol çizgisi kupona GİRMEMELİ
    a1, k1 = ay("ERKENKUS_V1", 1.35, 1)
    a2, k2 = ay("SARI_JOKER_V1", 1.35, 2)
    r = uret([a1, a2], {"ERKENKUS_V1": k1, "SARI_JOKER_V1": k2}, hedef=1.80)
    for x in r:
        if any(_kontrol_mu(a["ajan"]) for a in x["ayaklar"]):
            hata.append("kontrol çizgisi kupona girdi")
            break
    # 2) Hedef bandı: üretilen her kupon bantta olmalı
    ad, kr = [], {}
    for i in range(6):
        a, k = ay(f"A{i}_V1", 1.35, i, kenar=0.02)
        ad.append(a)
        kr[f"A{i}_V1"] = k
    r = uret(ad, kr, hedef=1.80, en_cok=20)
    if not r:
        hata.append("bantta kupon üretilmedi (1,35×1,35=1,82)")
    for x in r:
        if not (1.80 <= x["oran"] <= 1.80 * ORAN_TAVAN_KAT + 1e-9):
            hata.append(f"bant dışı kupon: oran {x['oran']:.3f}")
            break
    # 3) Üç olasılık sıralı olmalı: alt ≤ ajan
    if r:
        x = r[0]
        if not (x["sans_alt"] <= x["sans_ajan"] + 1e-9):
            hata.append("alt sınır ajan şansından büyük")
    # 3b) ⚠️ TABAN ÖLÇÜMDEN GELİR (28.11.2026'da değişti).
    #     Eskiden "ham 1/oran + kenar" idi; ölçüm çürüttü:
    #       master söylenen %48,2 → gerçek %35,3 (−12,9 puan)
    #       master ayakları isabet %72,0 · ham ima %81,3 (−9,3 puan)
    #     Yani ayak fiyatın GERİSİNDEyken üstüne kenar ekleniyordu.
    #     Artık taban, aynı bantta ÖLÇÜLEN orandır.
    #     Gerçek vaka: 1,21'lik ayak, 1,20 bandı ölçülen %68,5.
    #     Doğru taban 0,685. Eski kural 1/1,21 + kenar = 0,842 verirdi.
    tbl = {1.20: {"n": 874, "isabet": 0.685}}
    a, k = ay("E_V1", 1.21, 11, kenar=0.016, yeterli=True, ima=1.166)
    p = ayak_olasiliklari(a, k, tbl)
    if abs(p["ajan"] - 0.685) > 1e-9:
        hata.append(f"taban ölçümden gelmedi: {p['ajan']:.4f} ≠ 0,685")
    if p["ajan"] >= 1.0 / 1.21:
        hata.append("taban hâlâ ham fiyatın üstünde — şişme sürüyor")
    if p.get("taban") != "olcum":
        hata.append(f"taban kaynağı 'olcum' değil: {p.get('taban')}")
    # alt sınır ölçülen tabanın ALTINDA olmalı (binom belirsizliği)
    if not (p["alt"] < p["ajan"]):
        hata.append("ölçülen bantta alt sınır tabana eşit çıktı")
    # 3c) Bandın ölçümü yoksa UYDURMA YOK: fiyat tabanına düşer
    p2 = ayak_olasiliklari(a, k, {})
    if p2.get("taban") != "fiyat":
        hata.append("ölçümsüz bantta fiyat tabanına düşülmedi")
    if abs(p2["ajan"] - p2["piyasa"]) > 1e-9:
        hata.append("ölçüm yokken ajan tabanı piyasadan ayrıldı — "
                    "kanıtsız iddia")
    # 4) Kanıtsız ajanda da kenar UYGULANMAMALI (kural korunuyor)
    a, k = ay("X_V1", 1.50, 9, kenar=0.20, yeterli=False)
    p = ayak_olasiliklari(a, k, {})
    if abs(p["ajan"] - p["piyasa"]) > 1e-9:
        hata.append("kanıtsız ajanın kenarı uygulandı")
    # 4b) ⚠️ KANITLI ajanın kenarı da ARTIK OTOMATİK EKLENMİYOR.
    #     Ölçülmüş bant varken ajanın iddiası tabanı değiştirmemeli.
    a2, k2 = ay("Z_V1", 1.21, 12, kenar=0.20, yeterli=True, ima=1.166)
    if abs(ayak_olasiliklari(a2, k2, tbl)["ajan"] - 0.685) > 1e-9:
        hata.append("kanıtlı ajanın kenarı ölçülen tabanı kaydırdı")
    # 5) Aynı maçtan iki ayak olmamalı
    b1, kb1 = ay("B1_V1", 1.35, 7)
    b2, kb2 = ay("B2_V1", 1.35, 7)
    r = uret([b1, b2], {"B1_V1": kb1, "B2_V1": kb2}, hedef=1.80)
    for x in r:
        if len({a["mac_id"] for a in x["ayaklar"]}) != x["ayak"]:
            hata.append("aynı maçtan iki ayak aynı kupona girdi")
            break
    # 5b) KUPON İÇİ ajan tavanı — tek ajandan 4 ayak olmamalı
    ad3, kr3 = [], {}
    for i in range(6):
        a, k = ay("TEK_V1", 1.17, 200 + i, kenar=0.05)
        ad3.append(a)
        kr3["TEK_V1"] = k
    r = uret(ad3, kr3, hedef=1.80, en_cok=10)
    for x in r:
        from collections import Counter as _C2
        if max(_C2(a["ajan"] for a in x["ayaklar"]).values()) >                 KUPON_ICI_AJAN_TAVAN:
            hata.append("tek ajandan tavandan fazla ayak aynı kuponda")
            break
    # 6) Tek ajan tavanı
    ad2, kr2 = [], {}
    for i in range(8):
        a, k = ay(f"C{i}_V1", 1.35, 100 + i, kenar=0.0 if i else 0.10)
        ad2.append(a)
        kr2[f"C{i}_V1"] = k
    r = uret(ad2, kr2, hedef=1.80, en_cok=10)
    from collections import Counter
    say = Counter(a["ajan"] for x in r for a in x["ayaklar"])
    if say and max(say.values()) > AJAN_TAVAN:
        hata.append(f"tek ajan {max(say.values())} kuponda "
                    f"(tavan {AJAN_TAVAN})")
    # 6b) RASTGELE İKİZ aynı bandı üretmeli (seçim farklı, kural aynı)
    ad4, kr4 = [], {}
    for i in range(8):
        a, k = ay(f"D{i}_V1", 1.35, 300 + i, kenar=0.01)
        ad4.append(a)
        kr4[f"D{i}_V1"] = k
    r_ak = uret(ad4, kr4, hedef=1.80, en_cok=4)
    r_ra = uret(ad4, kr4, hedef=1.80, en_cok=4, rastgele=True)
    for ad_, rr in (("akıllı", r_ak), ("ikiz", r_ra)):
        for x in rr:
            if not (1.80 <= x["oran"] <= 1.80 * ORAN_TAVAN_KAT + 1e-9):
                hata.append(f"{ad_} bant dışı kupon üretti")
                break
    if r_ak and r_ra:
        # Akıllı seçim, rastgeleden DAHA İYİ ya da eşit şans vermeli
        if r_ak[0]["sans_ajan"] < max(x["sans_ajan"] for x in r_ra) - 1e-9:
            hata.append("akıllı seçim rastgeleden kötü kupon seçti")
    # 6c) Defter biçimi: hangi sayının deftere girdiği belirsiz kalmasın
    if r_ak:
        d = defter_bicimi(r_ak[0])
        x = r_ak[0]
        for alan, bek in (("sans", x["sans_ajan"]),
                          ("fiyat_sansi", x["sans_piyasa"]),
                          ("bek_getiri", x["ev_ajan"])):
            if abs(d[alan] - bek) > 1e-12:
                hata.append(f"defter biçimi {alan} yanlış eşleşti")
        if len(d["ayaklar"]) != x["ayak"]:
            hata.append("defter biçimi ayak sayısı tutmadı")
        if not all("bet_id" in a for a in d["ayaklar"]):
            hata.append("defter biçiminde bet_id yok — kupon kapanamaz")
    # 7) KPI bayrağı doğru mu
    if r:
        for x in r:
            if x["kpi"] != (x["ev_ajan"] >= KPI_EV):
                hata.append("kpi bayrağı ev_ajan ile tutarsız")
                break

    # ── HEDEF ODAKLI ÜRETİM (kullanıcı kararı 15.11.2026) ────────────
    # 8) TEKLİ KUPON ÜRETİLMEMELİ. Tek ayak bir bahistir, montaj değil.
    ad5, kr5 = [], {}
    for i in range(4):
        a, k = ay(f"T{i}_V1", 1.85, 400 + i, kenar=0.01)
        ad5.append(a)
        kr5[f"T{i}_V1"] = k
    r5 = uret(ad5, kr5, hedef=1.80, en_cok=10)
    if any(x["ayak"] < ASGARI_AYAK for x in r5):
        hata.append("tek ayaklı kupon üretildi — ASGARI_AYAK çiğnendi")

    # 9) UCUZ AYAKLA HEDEFE ULAŞILABİLMELİ.
    #    Ölçülen en iyi yol 5 ayak × 1,12. MAKS_AYAK=4 iken 1,12^4=1,57
    #    ve bu yol hiç kurulamıyordu — sessiz bir kısıttı.
    ad6, kr6 = [], {}
    for i in range(8):
        a, k = ay(f"U{i}_V1", 1.12, 500 + i, kenar=0.0)
        ad6.append(a)
        kr6[f"U{i}_V1"] = k
    r6 = uret(ad6, kr6, hedef=1.60, en_cok=10)
    if not r6:
        hata.append("ucuz ayaklarla (1,12) hedefe ulaşılamadı — "
                    f"MAKS_AYAK={MAKS_AYAK} yetersiz")
    elif min(x["ayak"] for x in r6) < 5:
        hata.append("1,12 ayakla 1,60'a 5'ten az ayakla ulaşıldı — "
                    "oran çarpımı yanlış")

    # 10) MERDİVEN: her hedef için kupon, her kupon KENDİ bandında
    ad7, kr7 = [], {}
    for i in range(10):
        a, k = ay(f"M{i}_V1", 1.26, 600 + i, kenar=0.005)
        ad7.append(a)
        kr7[f"M{i}_V1"] = k
    merd = hedef_merdiveni(ad7, kr7, hedefler=(1.60, 1.80), her_hedef=2)
    if not merd:
        hata.append("hedef merdiveni hiç kupon üretmedi")
    for x in merd:
        h = float(x.get("hedef") or 0)
        if not h:
            hata.append("merdiven kuponunda hedef yazılı değil")
            break
        if not (h <= x["oran"] <= h * ORAN_TAVAN_KAT + 1e-9):
            hata.append(f"merdiven kuponu kendi bandında değil: "
                        f"hedef {h:.2f}, oran {x['oran']:.3f}")
            break
    # 10b) Sahte çeşitlilik: aynı ayak merdivenin her basamağında olmasın
    from collections import Counter as _C3
    say7 = _C3(a["bet_id"] for x in merd for a in x["ayaklar"])
    if say7 and max(say7.values()) > 2:
        hata.append(f"aynı ayak {max(say7.values())} alternatifte — "
                    "merdiven sahte çeşitlilik üretti")

    # ── EV SIRALAMASI ve TAKIM KARMASI (28.11.2026) ──────────────
    # ⚠️ Kupon EV'si çarpanlara ayrılır: EV+1 = Π(pᵢ·oᵢ). Sıralama
    # OLASILIĞA göre yapılırsa en kötü çarpanlı bantlar (1,20 → 0,870 ·
    # 1,30 → 0,861) öne gelir; ucuz oldukları için olasılıkları yüksek
    # ama fiyatları o olasılığı ödemiyor.
    ad9, kr9 = [], {}
    # A: olasılığı YÜKSEK ama çarpanı düşük   (p=0,80 · o=1,10 → 0,88)
    # B: olasılığı düşük ama çarpanı YÜKSEK   (p=0,55 · o=1,80 → 0,99)
    a_, k_ = ay("DUSUK_V1", 1.10, 901, kenar=0.0)
    ad9.append(a_); kr9["DUSUK_V1"] = k_
    b_, k2_ = ay("YUKSEK_V1", 1.80, 902, kenar=0.0)
    ad9.append(b_); kr9["YUKSEK_V1"] = k2_
    tbl9 = {1.10: {"n": 400, "isabet": 0.80},
            1.80: {"n": 100, "isabet": 0.55}}
    z9 = [{**x, "_p": ayak_olasiliklari(x, kr9[x["ajan"]], tbl9)}
          for x in ad9]
    z9.sort(key=lambda x: -(x["_p"]["ajan"] * x["oran"]))
    if z9[0]["ajan"] != "YUKSEK_V1":
        hata.append("havuz EV'ye göre sıralanmıyor — olasılığı yüksek "
                    "ama çarpanı düşük ayak öne geçti")
    # Takım haritası bilinmeyen ajanı kendi başına saymalı (karma şartı
    # sessizce devre dışı kalmasın)
    if _takim("YOK_OLAN_AJAN") != "YOK_OLAN_AJAN":
        hata.append("bilinmeyen ajan takımı yanlış çözümlendi")

    # ── RİSK TAVANLI ÜRETİM (28.11.2026) ─────────────────────────
    # ⚠️ Hedef tutturmak ZORUNDA DEĞİL; risk tavanı AŞILAMAZ.
    # Eski merdivende ORAN_TAVAN_KAT (1,20) yüzünden "az riskli"
    # merdiven bile bandının dışına taşıyordu: hedef 1,45 → tavan 1,74,
    # üretilen kuponlar 1,61-1,69 (yani ORTA riskli) çıkıyordu.
    adR, krR = [], {}
    for i in range(8):
        a, k = ay(f"R{i}_V1", 1.22, 700 + i, kenar=0.0)
        adR.append(a)
        krR[f"R{i}_V1"] = k
    tblR = {1.20: {"n": 500, "isabet": 0.70}}
    rz = az_riskli_kuponlar(adR, krR, bant_tablosu=tblR, en_cok=10)
    if not rz:
        hata.append("risk tavanlı üretim hiç kupon vermedi")
    for x in rz:
        if not (1.15 <= x["oran"] < 1.50):
            hata.append(f"risk tavanı aşıldı: oran {x['oran']:.3f}")
            break
    # Tavan parametreyle daraltılabilmeli
    rz2 = az_riskli_kuponlar(adR, krR, bant_tablosu=tblR, ust=1.30,
                             en_cok=10)
    for x in rz2:
        if x["oran"] >= 1.30:
            hata.append(f"daraltılmış tavan aşıldı: {x['oran']:.3f}")
            break
    # EV'ye göre sıralı olmalı (en iyi önce)
    if len(rz) > 1 and rz[0]["ev_ajan"] < rz[-1]["ev_ajan"] - 1e-9:
        hata.append("risk tavanlı kuponlar EV'ye göre sıralı değil")

    # ── KUPON KARNESİ (28.11.2026) ───────────────────────────────
    # 12) İki orantının farkı: z doğru yönde ve büyüklükte olmalı
    if abs(_oran_farki_z(0.60, 100, 0.40, 100) - 2.887) > 0.01:
        hata.append(f"z hesabı yanlış: {_oran_farki_z(0.60,100,0.40,100):.3f}")
    if _oran_farki_z(0.5, 0, 0.5, 10) != 0.0:
        hata.append("örneklemsiz karşılaştırmada z sıfır değil")
    if _oran_farki_z(0.5, 50, 0.5, 50) != 0.0:
        hata.append("eşit oranlarda z sıfır olmalı")
    # ⚠️ Yön: ilk argüman daha iyiyse z ARTI olmalı. Ters olursa ekranda
    # "rastgele daha iyi" yazarken "anlamlı iyi" rozeti çıkardı.
    if _oran_farki_z(0.70, 80, 0.50, 80) <= 0:
        hata.append("z işareti ters")

    # 11) Defter gerekçesi kuponun KENDİ hedefini yazmalı; sabit
    #     HEDEF_ORAN yazmak 1,60'a oturan kuponu "hedef 1,80" diye
    #     kaydeder ve gerekçeyi yalan yapardı.
    if merd:
        x = merd[0]
        d = defter_bicimi(x)
        if f"hedef {float(x['hedef']):.2f}" not in d["gerekce_ek"]:
            hata.append("defter gerekçesi kuponun kendi hedefini yazmıyor")
    return hata


# ──────────────────────────────────────────────────────────────────
# KUPON TAKIMI KARNESİ — üç varyant yan yana
# ──────────────────────────────────────────────────────────────────
# Kullanıcı (28.11.2026): "kupon ajanının performansını ölçmeliyiz ACİL."
#
# ⚠️ ASIL SORU "Master kâr etti mi" DEĞİL. Bütün defter fiyatın
# gerisinde; Master'ın da eksi olması beklenir. Asıl sorular:
#   1) Akıllı montaj RASTGELE montajdan iyi mi?      (Master ↔ İkiz)
#   2) Sınırları gevşetmek işe yarıyor mu?           (Master ↔ Geniş)
# Bu iki soru ancak yan yana koşan varyantlarla cevaplanır; tek başına
# bir getiri sayısı hiçbirini cevaplamaz.
VARYANT = (("KUPON_MASTER_V1", "MASTER", "akıllı · dar"),
           ("KUPON_GENIS_V1", "GENİŞ", "akıllı · geniş"),
           ("KUPON_IKIZ_V1", "İKİZ", "RASTGELE · kontrol"))


def _oran_farki_z(p1: float, n1: int, p2: float, n2: int) -> float:
    """İki orantının farkı için z. Örneklem yoksa 0."""
    if n1 < 1 or n2 < 1:
        return 0.0
    se = (p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2) ** 0.5
    return (p1 - p2) / se if se > 0 else 0.0


def kupon_karnesi(conn) -> dict:
    """Üç varyantın kupon karnesi + Master'ın kalibrasyonu."""
    out = {"varyantlar": [], "kalibrasyon": None, "karsilastirma": []}
    bilgi = {}
    for pid, ad, aciklama in VARYANT:
        r = conn.execute(
            "SELECT num_legs, combined_odds, status FROM paper_coupons "
            "WHERE portfolio_id = ? AND status IN ('won','lost')",
            (pid,)).fetchall()
        n = len(r)
        kaz = sum(1 for x in r if x[2] == "won")
        roi = sum((float(x[1] or 0) - 1 if x[2] == "won" else -1.0)
                  for x in r) / n if n else 0.0
        d = {"pid": pid, "ad": ad, "aciklama": aciklama, "n": n,
             "p": (kaz / n) if n else 0.0, "roi": roi,
             "oran": (sum(float(x[1] or 0) for x in r) / n) if n else 0.0,
             "ayak": (sum(int(x[0] or 0) for x in r) / n) if n else 0.0}
        out["varyantlar"].append(d)
        bilgi[pid] = d

    def kiyas(a, b, soru):
        x, y = bilgi.get(a), bilgi.get(b)
        if not x or not y or not x["n"] or not y["n"]:
            return {"soru": soru, "hazir": False,
                    "not": f"{x['ad'] if x else a} n={x['n'] if x else 0} · "
                           f"{y['ad'] if y else b} n={y['n'] if y else 0} — "
                           f"henüz karşılaştırılamaz"}
        z = _oran_farki_z(x["p"], x["n"], y["p"], y["n"])
        return {"soru": soru, "hazir": True, "a": x["ad"], "b": y["ad"],
                "fark_p": x["p"] - y["p"], "fark_roi": x["roi"] - y["roi"],
                "z": z, "anlamli": abs(z) >= 2.0,
                # ⚠️ Oran seviyeleri farklıysa isabet farkı tek başına
                # anlam taşımaz; ekranda ikisi de yazılıyor.
                "oran_a": x["oran"], "oran_b": y["oran"]}

    out["karsilastirma"] = [
        kiyas("KUPON_MASTER_V1", "KUPON_IKIZ_V1",
              "Akıllı montaj rastgeleden iyi mi?"),
        kiyas("KUPON_GENIS_V1", "KUPON_MASTER_V1",
              "Sınırları gevşetmek işe yarıyor mu?")]

    # Master'ın DEFTERDEKİ kalibrasyonu: söylediği şans tuttu mu?
    try:
        r = conn.execute(
            "SELECT COUNT(*), AVG(sans), "
            "       SUM(CASE WHEN durum='kazandi' THEN 1 ELSE 0 END) "
            "FROM ferhan_kupon WHERE tip='master' "
            "AND durum IN ('kazandi','kaybetti')").fetchone()
        n = int(r[0] or 0)
        if n:
            soy = float(r[1] or 0)
            ger = int(r[2] or 0) / n
            out["kalibrasyon"] = {"n": n, "soylenen": soy, "gercek": ger,
                                  "fark": ger - soy}
    except Exception:
        pass
    return out

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    h = kendi_testi()
    print("kendi testi:", "TEMİZ" if not h else f"{len(h)} sorun")
    for x in h:
        print("  ", x)
