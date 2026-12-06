"""
KUPON FİŞİ — iddaa bülten/kupon yapısına yakın gösterim
=========================================================
Kullanıcı kararı 15.11.2026:
  "Kuponlar iddaa'daki görünüm ve yapıya, deneyime benzemeli."
  "Çok karışık görünüyoruz, ilkel ve karışık."

Önceki gösterim etiket/değer çipleri (MASTER · 4 AYAK · ŞANS · DURUM) ve
tek satıra sıkışmış ayaklardı — bir bahis kuponuna hiç benzemiyordu.

Bahis kuponunun yapısı sabittir ve okuyan onu ezbere bilir:
    başlık : kupon tipi · maç sayısı · toplam oran
    ayak   : saat · lig / ev – deplasman / pazar · seçim · oran
    altlık : TOPLAM ORAN · KUPON TUTARI · MAKSİMUM KAZANÇ
Bu sıra bilinçli: göz önce ne oynadığını, sonra ne kazanacağını arar.

⚠️ ÖLÇÜM FİŞİN İÇİNE KARIŞMAZ. Şans, kanıt ve kenar ayrı bir şeritte
durur. Bahis şirketinin kuponunda o sayılar yoktur; onları fişin içine
koymak hem kalabalık yapar hem de "bu da kuponun bir parçası" izlenimi
verir. Bizim kattığımız değer orada, ama kendi yerinde.
"""
from __future__ import annotations

import sys
from pathlib import Path

# ⚠️ 02_VERI yola eklenmezse `import kupon_sinif` sessizce düşer ve risk
# rozeti HİÇ basılmaz — kupon normal görünür, ölçümün en net bulgusu
# (orta bant −%38,4) ekrana çıkmaz. Kendi testi bunu yakaladı.
_KOK = Path(__file__).resolve().parent
for _p in (str(_KOK), str(_KOK.parent / "02_VERI")):
    if _p not in sys.path:
        sys.path.append(_p)

# ── Pazar adları: VERİDEN çıkarıldı, uydurulmadı ────────────────────
# Soldaki kodlar ferhan_kupon_ayak.market / .pick'te GERÇEKTEN geçen
# değerler (15.11.2026'da sayıldı). Yeni bir pazar eklenirse burada
# karşılığı yoksa kodun kendisi yazılır — sessizce boş kalmaz.
PAZAR_ADI = {
    "1X2": "Maç Sonucu",
    "CIFTE_SANS": "Çifte Şans",
    "ALT_25": "2,5 Alt/Üst",
    "UST_25": "2,5 Alt/Üst",
    "ALT_UST": "Alt/Üst",
    "KG_VAR": "Karşılıklı Gol",
    "KG_YOK": "Karşılıklı Gol",
    "TEK_CIFT": "Tek/Çift",
    "HANDIKAP": "Handikaplı Maç Sonucu",
    "EV_ALT_UST": "Ev Sahibi Gol",
    "DEP_ALT_UST": "Deplasman Gol",
    "TOTAL_GOALS": "Toplam Gol",
    "1X2_BTTS": "Maç Sonucu ve KG",
    "1X2_OU": "Maç Sonucu ve Alt/Üst",
    "OU_BTTS": "Alt/Üst ve KG",
    "IY_1X2": "İlk Yarı Sonucu",
    "IY_ALT_UST": "İlk Yarı Alt/Üst",
    "IY_KG": "İlk Yarı Karşılıklı Gol",
    "Y2_1X2": "2. Yarı Sonucu",
    "Y2_ALT_UST": "2. Yarı Alt/Üst",
}

# Seçim etiketleri. ⚠️ Beraberlik Türkiye bültenlerinde "0" yazılır,
# "X" değil — kullanıcı bunu "0" olarak okur.
SECIM_ADI = {
    "1": "1", "2": "2", "0": "0", "X": "0",
    "1X": "1-0", "12": "1-2", "X2": "0-2",
    "ALT": "Alt", "UST": "Üst", "ÜST": "Üst",
    "VAR": "Var", "YOK": "Yok",
    "TEK": "Tek", "CIFT": "Çift", "ÇİFT": "Çift",
}


def pazar_secim(market: str, pick: str) -> tuple[str, str]:
    """(pazar adı, seçim etiketi) — çizgi pick'in içindeyse ayıklanır.

    ALT_UST pazarında çizgi pick'e gömülü geliyor ("ÜST 1.5", "ALT 3.5").
    Çizgiyi pazar adına taşımak gerekiyor: "1,5 Alt/Üst → Üst". Çizgiyi
    seçimde bırakmak "Üst 1.5" gibi bülten dışı bir metin üretirdi.
    """
    m = str(market or "").strip().upper()
    p = str(pick or "").strip()
    pu = p.upper()
    parca = pu.split()
    if len(parca) == 2 and parca[0] in ("ALT", "ÜST", "UST"):
        cizgi = parca[1].replace(".", ",")
        return f"{cizgi} Alt/Üst", SECIM_ADI.get(parca[0], p)
    if m in ("ALT_25", "UST_25"):
        return "2,5 Alt/Üst", SECIM_ADI.get(pu, p)
    ad = PAZAR_ADI.get(m, m.replace("_", " ").title())
    return ad, SECIM_ADI.get(pu, p)


# ⚠️ KAYITLI SAAT UTC, EKRANDAKİ SAAT TÜRKİYE SAATİ OLMALI.
# Kullanıcı (15.11.2026): "bazı maçlar yine geçmiş, iddaa.com'da
# bulamıyorum, saat vs." — sebep buydu: `kickoff_utc` UTC tutuluyor ama
# fişe olduğu gibi basılıyordu. Kullanıcı onu TR saati sanıp maçı 3 saat
# erken görüyor; bültende o saatte maç olmadığı için de bulamıyor.
#
# Verinin UTC olduğu ÖLÇÜLDÜ, sütun adına güvenilmedi:
#   · kickoff saat dağılımı 17-19'da tepe yapıyor. TR olsaydı Avrupa
#     akşam maçları 14-16 UTC'ye düşerdi — o saatte oynanmıyor.
#     UTC kabul edilince TR 20-22 çıkıyor: bülten saatleri tam bu.
#   · settled_at − kickoff en küçük +1,8 saat (maç ~1,9 saat sürer).
#     İkisi farklı dilimde olsa bu fark eksi ya da +4,8 olurdu.
#
# Türkiye 2016'dan beri yaz saati uygulamıyor; sabit UTC+3 güvenli.
TR_FARKI_SAAT = 3


def _saat(kickoff) -> str:
    """UTC kickoff → '02.11  23:15' (Türkiye saati).

    Biçim bozuksa BOŞ döner; uydurma tarih yazmak kuponun en güvenilen
    alanını yalan yapardı.
    """
    import datetime as _dt
    s = str(kickoff or "")
    if len(s) < 16 or "T" not in s:
        return ""
    try:
        t = _dt.datetime.fromisoformat(s[:19])
    except Exception:
        return ""
    t = t + _dt.timedelta(hours=TR_FARKI_SAAT)
    return f"{t.day:02d}.{t.month:02d}  {t.hour:02d}:{t.minute:02d}"


def simdi_iso(pay_dk: int = 0) -> str:
    """Şimdi + pay, kickoff ile AYNI biçimde (saat dilimsiz ISO)."""
    import datetime as _dt
    t = _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None)
    return (t + _dt.timedelta(minutes=pay_dk)).isoformat(timespec="seconds")


def basladi_mi(ayak: dict, esik: str = None) -> bool:
    """Bu ayağın maçı başladı mı? Saati bilinmiyorsa BAŞLAMIŞ sayılır.

    ⚠️ Bilinmeyeni "oynanabilir" saymak, oynanamayacak kuponu karar
    bekleyen listesine koyar — kullanıcının şikâyeti tam buydu.
    """
    ko = str(ayak.get("kickoff") or "")
    return (not ko) or ko <= (esik or simdi_iso())


def oynanabilir(kupon: dict, esik: str = None) -> bool:
    """Kuponun BÜTÜN ayakları henüz başlamamışsa oynanabilir."""
    esik = esik or simdi_iso()
    ayaklar = kupon.get("ayaklar") or []
    return bool(ayaklar) and not any(basladi_mi(a, esik) for a in ayaklar)


def _n(v, b: int = 2) -> str:
    return f"{float(v or 0):.{b}f}".replace(".", ",")


def kupon_orani(oran) -> float:
    """Kupon oranını 2 haneye AŞAĞI yuvarla (bülten davranışı).

    ⚠️ Yuvarlama yönü önemli. Ayakların çarpımı 1,8172 iken ekranda
    "1,82" yazıp ödemeyi 1,8172'den hesaplarsak kullanıcı 100 × 1,82 =
    182 bekler, 181,72 görür — aritmetiği tutmayan bir fiş. Yukarı
    yuvarlayıp 182,00 yazmak ise kazancı OLDUĞUNDAN FAZLA gösterir.
    Aşağı yuvarlama ikisini de çözer: ekranda 1,81 ve 181,00, hem
    tutarlı hem de asla fazla vaat etmiyor.
    """
    return int(float(oran or 0) * 100) / 100.0


def _tl(v) -> str:
    return "{:,.2f}".format(float(v or 0)).replace(",", "#") \
        .replace(".", ",").replace("#", ".") + " ₺"


def _kacir(s) -> str:
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


TIP_ADI = {"master": "KOMBİNE", "normal": "KOMBİNE", "canli": "CANLI",
           "hedef": "KOMBİNE", "saglam": "SAĞLAM"}
DURUM_ADI = {"acik": ("Açık", "ac"), "kazandi": ("Kazandı", "kz"),
             "kaybetti": ("Kaybetti", "kb"), "iptal": ("İptal", "ip")}
AYAK_IM = {"won": ("✓", "kz"), "lost": ("✗", "kb"), "void": ("—", "ip")}


def fis(k: dict, bahis: float = 100.0) -> str:
    """Tek kuponu BAHİS FİŞİ olarak çiz (HTML)."""
    ayaklar = k.get("ayaklar") or []
    n = len(ayaklar)
    oran = kupon_orani(k.get("oran"))
    tip = TIP_ADI.get(str(k.get("tip") or ""), "KUPON")
    if n == 1:
        tip = "TEK MAÇ"
    durum = str(k.get("durum") or "acik")
    d_ad, d_cls = DURUM_ADI.get(durum, ("", ""))
    b = float(k.get("gercek_bahis") or k.get("bahis") or bahis)
    # Ödeme EKRANDAKİ orandan hesaplanır: fişin aritmetiği kendi içinde
    # tutmalı. Defterin muhasebesi ham oranı kullanmaya devam ediyor.
    pot = b * oran

    esik = simdi_iso()
    satir = []
    for a in ayaklar:
        pz, sc = pazar_secim(a.get("market"), a.get("pick"))
        im = AYAK_IM.get(str(a.get("durum") or ""), ("", ""))
        rozet = (f"<i class='kf-im {im[1]}'>{im[0]}</i>" if im[0] else "")
        # Sonucu henüz yokken maçı başlamışsa bunu SÖYLE: saati geçmiş
        # ayağı sessizce normal göstermek kuponu oynanabilir sanmaya
        # yol açıyordu.
        if not im[0] and basladi_mi(a, esik):
            rozet = "<i class='kf-im gec'>başladı</i>"
        ust = _saat(a.get("kickoff"))
        # ⚠️ Lig kodu bu veride %94 oranında 'ALL' — yani lig bilgisi
        # yok demek. "ALL" yazmak bilgi vermiyor, satırı kirletiyor.
        lig = str(a.get("lig") or "").strip()
        lig = "" if lig.upper() in ("ALL", "NONE", "-") else _kacir(lig)
        if lig:
            ust = (ust + "  ·  " + lig) if ust else lig
        satir.append(
            "<div class='kf-ayak'>"
            "<div class='kf-ust'>" + _kacir(ust) + "</div>"
            "<div class='kf-mac'>" + _kacir(a.get("ev")) +
            " <span>–</span> " + _kacir(a.get("dep")) + rozet + "</div>"
            "<div class='kf-alt'><span class='kf-pz'>" + _kacir(pz) +
            "<i class='kf-ajan' title='bu ayağı öneren ajan'>" +
            _kacir(str(a.get("ajan") or "?").rsplit("_", 1)[0]) + "</i>"
            "</span><span class='kf-sc'>" + _kacir(sc) +
            "</span><span class='kf-or'>" + _n(a.get("oran")) + "</span>"
            "</div></div>")

    # ⚠️ RİSK SINIFI ve ÖNCELİK ROZETİ — ölçümden geliyor, sezgiden
    # değil (kupon_sinif.py): az riskli sınıf ROI −%1,6, orta bant
    # −%38,4. Rozet "kazandırır" demez, "ölçülen en az kaybettiren
    # sınıf" der.
    try:
        import kupon_sinif as _KS
        _o = _KS.oncelikli(k)
    except Exception:
        _o = {"oncelik": False, "sinif": "", "sebep": ""}
    rozet = ""
    if _o.get("sinif"):
        _rc = {"az riskli": "az", "orta riskli": "orta",
               "yüksek riskli": "yuk"}.get(_o["sinif"], "")
        rozet = ("<span class='kf-risk " + _rc + "' title='" +
                 _kacir(_o.get("sebep")) + "'>" +
                 _kacir(_KS.SINIF_ETIKET.get(_o["sinif"], _o["sinif"]))
                 + "</span>")
        if _o.get("oncelik"):
            rozet = ("<span class='kf-oncelik' title='" +
                     _kacir(_o.get("sebep")) + "'>★ ÖNCELİKLİ</span>"
                     + rozet)
    return (
        "<div class='kf" + (" kf-one" if _o.get("oncelik") else "") + "'>"
        "<div class='kf-bas'><span class='kf-tip'>" + tip + "</span>"
        + rozet +
        "<span class='kf-mac-adet'>" + str(n) + " MAÇ</span>"
        "<span class='kf-durum " + d_cls + "'>" + d_ad + "</span></div>"
        + "".join(satir) +
        "<div class='kf-dip'>"
        "<div class='kf-dip-s'><span>TOPLAM ORAN</span><b>" + _n(oran) +
        "</b></div>"
        "<div class='kf-dip-s'><span>KUPON TUTARI</span><b>" + _tl(b) +
        "</b></div>"
        "<div class='kf-dip-s kf-kazanc'><span>MAKSİMUM KAZANÇ</span><b>"
        + _tl(pot) + "</b></div>"
        "</div></div>")


def journal(kupon: dict) -> str:
    """GEREKÇE (oyundan önce) + SONUÇ NOTU (oyundan sonra).

    ⚠️ Kullanıcı (28.11.2026): "ajanlardaki gerekçeler gibi kupon
    gerekçeleri de olmalı, oynamadan önce VE oyundan sonra — journal
    mantığı."
    İkisi YAN YANA durmalı: gerekçe NEDEN oynandığını, sonuç notu NE
    OLDUĞUNU yazar. Ayrı yerlerde dururlarsa kimse ikisini karşılaştırıp
    ders çıkarmaz — journal'ın bütün değeri o karşılaştırmada.
    """
    g = str(kupon.get("gerekce") or "").strip()
    sn = str(kupon.get("sonuc_notu") or "").strip()
    if not g and not sn:
        return ""
    par = []
    if g:
        par.append(
            "<details class='kf-jr'><summary>gerekçe · oynamadan önce"
            "</summary><pre>" + _kacir(g) + "</pre></details>")
    if sn:
        par.append(
            "<details class='kf-jr son'><summary>sonuç notu · oyundan "
            "sonra</summary><pre>" + _kacir(sn) + "</pre></details>")
    return "<div class='kf-jr-sar'>" + "".join(par) + "</div>"


def olcu_seridi(k: dict) -> str:
    """Bizim kattığımız sayılar — fişin DIŞINDA, kendi şeridinde."""
    sans = float(k.get("sans") or 0)
    fiyat = float(k.get("fiyat_sansi") or 0)
    ayaklar = k.get("ayaklar") or []
    kanitli = sum(1 for a in ayaklar if a.get("kanit"))
    # ⚠️ Etiketler BÜYÜK HARFLE yazılı, CSS text-transform ile değil.
    # CSS'in uppercase'i Türkçe'de bozuyor: "dediği" → "DEDIĞI" (noktalı
    # i büyük harfte İ olmalı). Tarayıcı dil kuralını uygulamıyor.
    p = []
    p.append("<span><i>KAZANMA ŞANSI</i><b>" + _n(sans * 100, 1) +
             "%</b></span>")
    if fiyat:
        p.append("<span><i>FİYATIN DEDİĞİ</i><b>" + _n(fiyat * 100, 1) +
                 "%</b></span>")
    p.append("<span><i>KANITLI AYAK</i><b>" + str(kanitli) + "/" +
             str(len(ayaklar)) + "</b></span>")
    return "<div class='kf-olcu'>" + "".join(p) + "</div>"


# ----------------------------------------------------------------------
# KUPON KARTI — ajan kartının kupon karşılığı, daha detaylı
# ----------------------------------------------------------------------
# Kullanıcı (06.12.2026): "Kuponları da ajanlardaki karta benzer ama biraz
# daha detaylı, farklı konular da olduğundan birden fazla maç vs. gibi."
#
# Ajan kartı TEK bahsi gösterir. Kupon kartı göstermek zorunda olduğu üç
# şey daha var: ayakların birbiriyle çarpımı, kuponu BİTİREN ayak, ve her
# ayağın yanında o ajanın o pazardaki ÖLÇÜLEN sicili. Üçüncüsü kartın
# asıl değeri: modelin "bu ayak %90" demesi bedava, o ajanın o pazarda
# ölçülen %62'si pahalı bilgi.

# Hipotez hükmü — oynanıp oynanmadığına BAKMAZ.
HIPOTEZ_ADI = {
    "kazandi": ("OYNASAYDIK KAZANIRDI", "kz"),
    "kaybetti": ("OYNASAYDIK KAYBEDERDİK", "kb"),
    "iptal": ("İPTAL — BAHİS GERİ", "ip"),
    "acik": ("HENÜZ BELLİ DEĞİL", "ac"),
}


def _carpan_rozeti(sc: dict) -> str:
    """Ayağın yanındaki sicil rozeti: ölçülen isabet ve EV çarpanı.

    ⚠️ Çarpan (isabet × oran) 1'in altındaysa o ayak kuponu uzun vadede
    AŞAĞI çeker — isabeti %90 olsa bile. Kupon EV'si ayak çarpanlarının
    çarpımı olduğu için bu tek sayı ayağın değerini tam olarak söyler.
    Kanıt eşiğinin (30 tekil bahis) altındaysa hüküm YAZILMAZ: az veriyle
    "bu ajan kötü" demek izlenimi kanıt gibi sunmak olurdu.
    """
    if not sc or not sc.get("n"):
        return "<i class='kf-sc yok'>sicil yok</i>"
    n = int(sc.get("n") or 0)
    isabet = float(sc.get("isabet") or 0)
    carpan = float(sc.get("carpan") or 0)
    if not sc.get("yeterli"):
        return ("<i class='kf-sc az'>sicil " + _n(isabet * 100, 0) +
                "% · n=" + str(n) + " · kanıt az</i>")
    sinif = "iyi" if carpan >= 1.0 else "kotu"
    return ("<i class='kf-sc " + sinif + "'>sicil " + _n(isabet * 100, 0) +
            "% · çarpan " + _n(carpan, 3) + " · n=" + str(n) + "</i>")


def kart(kk: dict) -> str:
    """ferhan_kupon.kupon_karti() çıktısını karta çevir."""
    if not kk:
        return ""
    H = kk.get("hipotez") or {}
    durum = str(kk.get("durum") or "acik")
    ad, sinif = HIPOTEZ_ADI.get(durum, HIPOTEZ_ADI["acik"])
    oran = float(kk.get("oran") or 0)
    p = []

    # ── BAŞLIK: hipotez hükmü ────────────────────────────────────────
    p.append("<div class='kk'>")
    p.append("<div class='kk-bas " + sinif + "'>"
             "<b>" + ad + "</b>"
             "<span>" + str(kk.get("tip") or "") + " · " +
             str(kk.get("ayak") or 0) + " maç · oran " + _n(oran, 2) +
             "</span></div>")

    # ── HİPOTEZ ŞERİDİ: standart bahisle para ────────────────────────
    bahis = float(H.get("bahis") or 100.0)
    satir = ["<span><i>STANDART BAHİS</i><b>" + _tl(bahis) + "</b></span>"]
    if H.get("donen") is not None:
        satir.append("<span><i>DÖNERDİ</i><b>" +
                     _tl(float(H["donen"])) + "</b></span>")
        kar = float(H.get("kar") or 0)
        satir.append("<span class='" + ("kz" if kar > 0 else "kb") +
                     "'><i>KÂR</i><b>" + ("+" if kar > 0 else "") +
                     _tl(kar) + "</b></span>")
    satir.append("<span><i>SÖYLENEN ŞANS</i><b>" +
                 _n(float(H.get("soylenen") or 0) * 100, 1) + "%</b></span>")
    satir.append("<span><i>BAŞABAŞ</i><b>" +
                 _n(float(H.get("basabas") or 0) * 100, 1) + "%</b></span>")
    # Kanıta dayalı şans: ayak sicillerinden kurulan çarpım.
    sc_c = H.get("sicil_carpani")
    if sc_c:
        satir.append("<span class='" + ("kz" if sc_c >= 1 else "kb") +
                     "'><i>SİCİL ÇARPANI</i><b>" + _n(sc_c, 3) +
                     "</b></span>")
    p.append("<div class='kk-olcu'>" + "".join(satir) + "</div>")

    # ── AYAKLAR: sonuç + sicil ───────────────────────────────────────
    p.append("<div class='kk-ayaklar'>")
    for a in kk.get("ayaklar") or []:
        im, ims = AYAK_IM.get(str(a.get("sonuc") or ""), ("•", "ac"))
        pz, sc = pazar_secim(a.get("market") or "", a.get("pick") or "")
        kiran = " kiran" if a.get("sonuc") == "lost" else ""
        p.append("<div class='kk-ayak" + kiran + "'>")
        p.append("<span class='kk-im " + ims + "'>" + im + "</span>")
        p.append("<span class='kk-mac'>" +
                 _kacir(str(a.get("ev") or "")) + " – " +
                 _kacir(str(a.get("dep") or "")) +
                 ("<em>" + _kacir(str(a.get("skor"))) + "</em>"
                  if a.get("skor") else "") + "</span>")
        p.append("<span class='kk-pazar'>" + _kacir(pz) + " · <b>" +
                 _kacir(sc) + "</b></span>")
        p.append("<span class='kk-oran'>" + _n(a.get("oran") or 0, 2) +
                 "</span>")
        p.append("<span class='kk-ajan'>" +
                 _kacir(str(a.get("ajan") or "?").rsplit("_", 1)[0]) + "</span>")
        p.append(_carpan_rozeti(a.get("sicil") or {}))
        p.append("</div>")
    p.append("</div>")

    # ── JOURNAL: iki yakası ──────────────────────────────────────────
    J = kk.get("journal") or {}
    jp = []
    if J.get("once"):
        jp.append("<details class='kf-jr'><summary>gerekçe · oynamadan "
                  "önce</summary><pre>" + _kacir(J["once"]) +
                  "</pre></details>")
    if J.get("sonra"):
        # ⚠️ BAŞLIK SONUCA GÖRE. Kazanan kuponun notuna "niye tutmadı"
        # yazmak, notun kendisi "tüm ayaklar tuttu" derken okuyanı
        # şaşırtıyordu. Kaybedende soru "niye tutmadı", kazanan ve
        # iptalde "ne oldu".
        _b = ("niye tutmadı" if durum == "kaybetti" else "ne oldu")
        jp.append("<details class='kf-jr son' open><summary>" + _b +
                  " · oyundan sonra</summary><pre>" + _kacir(J["sonra"]) +
                  "</pre></details>")
    if jp:
        p.append("<div class='kf-jr-sar'>" + "".join(jp) + "</div>")

    # ── GERÇEK PARA: ölçümden AYRI, karıştırılmasın ──────────────────
    G = kk.get("gercek") or {}
    if G.get("oynandi") == 1:
        p.append("<div class='kk-gercek oyn'>GERÇEKTEN OYNANDI · bahis " +
                 _tl(float(G.get("bahis") or 0)) + " · dönen " +
                 _tl(float(G.get("donen") or 0)) + "</div>")
    else:
        p.append("<div class='kk-gercek'>OYNANMADI — yukarıdaki sayılar "
                 "hipotez, gerçek para değil</div>")
    p.append("</div>")
    return "".join(p)


CSS = """
<style>
/* ── KUPON KARTI ─────────────────────────────────────────────── */
.kk{border:1px solid var(--line-2);background:var(--panel);margin:0 0 10px;}
.kk-bas{display:flex;align-items:baseline;gap:10px;padding:7px 12px;
    border-bottom:1px solid var(--line-2);flex-wrap:wrap;}
.kk-bas b{font-size:12px;font-weight:800;letter-spacing:.06em;}
.kk-bas span{font-family:var(--mono,ui-monospace,monospace);font-size:10.5px;
    color:var(--ink-3);letter-spacing:.06em;}
.kk-bas.kz b{color:var(--yesil,#0b7a3b);}
.kk-bas.kb b{color:var(--kirmizi,#b3261e);}
.kk-bas.ac b{color:var(--ink-2);}
.kk-bas.ip b{color:var(--ink-3);}
.kk-olcu{display:flex;flex-wrap:wrap;gap:0;border-bottom:1px solid
    var(--line-2);background:var(--satir-alt,#f6f9fb);}
.kk-olcu span{flex:1 1 90px;padding:6px 10px;border-right:1px solid
    var(--line-2);display:flex;flex-direction:column;gap:1px;}
.kk-olcu span:last-child{border-right:0;}
.kk-olcu i{font-style:normal;font-size:8.5px;letter-spacing:.1em;
    color:var(--ink-3);font-family:var(--mono,ui-monospace,monospace);}
.kk-olcu b{font-size:12.5px;font-weight:700;}
.kk-olcu .kz b{color:var(--yesil,#0b7a3b);}
.kk-olcu .kb b{color:var(--kirmizi,#b3261e);}
.kk-ayak{display:flex;align-items:center;gap:8px;padding:6px 10px;
    border-bottom:1px solid var(--line-1,var(--line-2));flex-wrap:wrap;}
.kk-ayak:last-child{border-bottom:0;}
/* ⚠️ KIRAN AYAK: kuponu bitiren ayak sol kenarından işaretlenir.
   Kullanıcının sorduğu "niye tutmadı" sorusunun görsel cevabı bu. */
.kk-ayak.kiran{background:var(--kirmizi-zemin,#fdf3f2);
    box-shadow:inset 3px 0 0 var(--kirmizi,#b3261e);}
.kk-im{width:15px;text-align:center;font-weight:800;font-size:12px;}
.kk-im.kz{color:var(--yesil,#0b7a3b);}
.kk-im.kb{color:var(--kirmizi,#b3261e);}
.kk-im.ac,.kk-im.ip{color:var(--ink-3);}
.kk-mac{flex:1 1 190px;font-size:12px;font-weight:600;}
.kk-mac em{font-style:normal;margin-left:6px;padding:0 4px;font-size:10.5px;
    font-family:var(--mono,ui-monospace,monospace);background:var(--line-2);
    border-radius:2px;color:var(--ink-2);}
.kk-pazar{flex:0 1 150px;font-size:11px;color:var(--ink-2);}
.kk-oran{font-family:var(--mono,ui-monospace,monospace);font-size:12px;
    font-weight:700;min-width:38px;text-align:right;}
.kk-ajan{font-family:var(--mono,ui-monospace,monospace);font-size:9px;
    letter-spacing:.07em;padding:1px 5px;background:var(--line-2);
    border-radius:2px;color:var(--ink-2);}
.kf-sc{font-style:normal;font-family:var(--mono,ui-monospace,monospace);
    font-size:9.5px;letter-spacing:.03em;flex:0 0 auto;}
.kf-sc.iyi{color:var(--yesil,#0b7a3b);}
.kf-sc.kotu{color:var(--kirmizi,#b3261e);}
.kf-sc.az,.kf-sc.yok{color:var(--ink-3);}
.kk-gercek{padding:5px 12px;font-size:10px;letter-spacing:.05em;
    font-family:var(--mono,ui-monospace,monospace);color:var(--ink-3);
    border-top:1px solid var(--line-2);}
.kk-gercek.oyn{color:var(--yesil,#0b7a3b);font-weight:700;}
.kf{border:1px solid var(--line-2);border-radius:0;overflow:hidden;
    background:var(--panel);margin:0 0 2px;}
/* ⚠️ BÜLTEN ŞERİDİ: iddaa'da lig adı koyu bantta beyaz yazar; kupon
   fişinin başlığı da o bandın karşılığı. --serit ile app_v2'nin kart
   başlıkları AYNI şeridi kullanıyor — iki ayrı gri ton, aynı ürünün iki
   ayrı yerden tasarlandığı izlenimi verirdi. */
.kf-bas{display:flex;align-items:center;gap:10px;padding:6px 12px;
    background:var(--serit,#282F33);border-bottom:0;}
.kf-tip{font-family:var(--mono,ui-monospace,monospace);font-size:10px;
    letter-spacing:.12em;font-weight:700;color:var(--serit-ink,#fff);}
.kf-mac-adet{font-family:var(--mono,ui-monospace,monospace);font-size:10px;
    letter-spacing:.12em;color:var(--serit-dim,#c9d4da);}
.kf-risk{font-size:9.5px;font-weight:700;letter-spacing:.08em;
    padding:1px 6px;border-radius:2px;color:#fff;}
.kf-risk.az{background:var(--pos,#0a6a47);}
.kf-risk.orta{background:#8a6a0c;}
.kf-risk.yuk{background:var(--neg,#a52a1c);}
.kf-oncelik{font-size:9.5px;font-weight:700;letter-spacing:.08em;
    padding:1px 6px;border-radius:2px;background:#ffd54a;color:#3a2b00;}
/* Öncelikli fiş kenardan işaretli: listede göz onu ilk bulsun. */
.kf-one{border-left:3px solid #ffd54a;}
.kf-durum{margin-left:auto;font-size:11px;font-weight:600;padding:1px 8px;
    border-radius:10px;border:1px solid rgba(255,255,255,.25);
    color:var(--serit-ink,#fff);background:transparent;}
.kf-durum.kz{color:var(--pos);background:var(--pos-fill);border-color:transparent;}
.kf-durum.kb{color:var(--neg);background:var(--neg-fill);border-color:transparent;}
.kf-ayak{padding:7px 12px;border-bottom:1px solid var(--line);}
.kf-ayak:nth-child(even){background:var(--satir-alt,#eef2f4);}
.kf-ust{font-family:var(--mono,ui-monospace,monospace);font-size:10px;
    letter-spacing:.06em;color:var(--muted);}
.kf-mac{font-size:13.5px;font-weight:600;color:var(--ink);margin:1px 0 3px;
    line-height:1.3;}
.kf-mac span{font-weight:400;color:var(--muted);margin:0 2px;}
.kf-im{font-style:normal;margin-left:6px;font-weight:700;}
.kf-im.kz{color:var(--pos);} .kf-im.kb{color:var(--neg);}
.kf-im.ip{color:var(--muted);}
.kf-im.gec{font-size:10px;font-weight:600;color:var(--neg);
    background:var(--neg-fill);padding:0 6px;border-radius:9px;
    letter-spacing:.02em;}
.kf-alt{display:flex;align-items:center;gap:8px;}
.kf-pz{font-size:12px;color:var(--ink-2);flex:1 1 auto;}
/* ⚠️ Ayağı ÖNEREN AJAN fişte yazar. Kullanıcı: "kupon içinde hangi
   ajandan aldığını da yazmalı." Ajan adı olmadan kuponun kaybı kimseye
   yazılamaz; aynı ajanın aynı pazarda tekrar kaybettiği görülemez. */
.kf-ajan{font-style:normal;font-family:var(--mono,ui-monospace,monospace);
    font-size:9.5px;letter-spacing:.06em;color:var(--muted);
    margin-left:7px;padding:0 4px;border:1px solid var(--line-2);
    border-radius:2px;}
.kf-sc{font-size:12px;font-weight:700;color:var(--ink);padding:1px 9px;
    border:1px solid var(--line-2);border-radius:3px;background:var(--panel-2);
    flex:0 0 auto;min-width:40px;text-align:center;}
.kf-or{font-family:var(--mono,ui-monospace,monospace);font-size:13.5px;
    font-weight:700;color:var(--ink);flex:0 0 auto;min-width:46px;
    text-align:right;}
.kf-dip{padding:8px 12px;background:var(--panel-2);}
.kf-dip-s{display:flex;justify-content:space-between;align-items:baseline;
    padding:2px 0;}
.kf-dip-s span{font-family:var(--mono,ui-monospace,monospace);font-size:10px;
    letter-spacing:.12em;color:var(--muted);}
.kf-dip-s b{font-family:var(--mono,ui-monospace,monospace);font-size:13px;
    font-weight:600;color:var(--ink);}
.kf-kazanc{border-top:1px solid var(--line-2);margin-top:4px;padding-top:6px;}
.kf-kazanc b{font-size:15px;color:var(--brand);}
.kf-jr-sar{display:flex;gap:10px;flex-wrap:wrap;padding:0 12px 8px;}
.kf-jr{flex:1 1 240px;}
.kf-jr summary{cursor:pointer;font-family:var(--mono,ui-monospace,monospace);
    font-size:9.5px;letter-spacing:.1em;color:var(--muted);padding:3px 0;}
.kf-jr.son summary{color:var(--brand,#006D35);font-weight:700;}
.kf-jr pre{white-space:pre-wrap;font-size:11px;line-height:1.5;
    color:var(--ink-2);margin:4px 0 0;padding:7px 9px;
    background:var(--panel-2);border-left:2px solid var(--line-2);}
.kf-jr.son pre{border-left-color:var(--brand,#006D35);}
.kf-olcu{display:flex;gap:18px;flex-wrap:wrap;padding:5px 12px 9px;}
.kf-olcu span{display:flex;flex-direction:column;gap:1px;}
.kf-olcu i{font-style:normal;font-family:var(--mono,ui-monospace,monospace);
    font-size:9.5px;letter-spacing:.12em;color:var(--muted);}
.kf-olcu b{font-family:var(--mono,ui-monospace,monospace);font-size:12.5px;
    font-weight:600;color:var(--ink-2);}
</style>
"""


def kendi_testi() -> list[str]:
    hata = []
    # 1) Çizgi pick'ten pazar adına taşınmalı
    for mkt, pick, bek_pz, bek_sc in (
            ("ALT_UST", "ÜST 1.5", "1,5 Alt/Üst", "Üst"),
            ("ALT_UST", "ALT 3.5", "3,5 Alt/Üst", "Alt"),
            ("UST_25", "UST", "2,5 Alt/Üst", "Üst"),
            ("ALT_25", "ALT", "2,5 Alt/Üst", "Alt"),
            ("1X2", "1", "Maç Sonucu", "1"),
            ("CIFTE_SANS", "12", "Çifte Şans", "1-2"),
            ("KG_YOK", "YOK", "Karşılıklı Gol", "Yok")):
        pz, sc = pazar_secim(mkt, pick)
        if (pz, sc) != (bek_pz, bek_sc):
            hata.append(f"{mkt}/{pick} → ({pz}, {sc}) ≠ ({bek_pz}, {bek_sc})")
    # 2) Beraberlik "0" olmalı, "X" değil
    if pazar_secim("1X2", "X")[1] != "0":
        hata.append("beraberlik 'X' gösteriliyor, bültende '0' yazar")
    # 3) Bozuk kickoff uydurma tarih üretmemeli
    for k in (None, "", "abc", "2026-11-02"):
        if _saat(k) != "":
            hata.append(f"bozuk kickoff'tan tarih uyduruldu: {k!r}")
    # ⚠️ SAAT DİLİMİ: kayıt UTC, ekran TÜRKİYE saati. Bu dönüşüm
    # atlanırsa maç 3 saat ERKEN görünür; kullanıcı onu geçmiş sanar ve
    # bültende o saatte bulamaz (yaşandı, 15.11.2026).
    if _saat("2026-11-02T20:15:00") != "02.11  23:15":
        hata.append(f"UTC→TR dönüşümü yok: {_saat('2026-11-02T20:15:00')}")
    # Gün sınırı: 22:30 UTC ertesi gün 01:30 TR
    if _saat("2026-11-15T22:30:00") != "16.11  01:30":
        hata.append(f"gün sınırı yanlış: {_saat('2026-11-15T22:30:00')}")
    # Ay/yıl sınırı
    if _saat("2026-12-31T22:00:00") != "01.01  01:00":
        hata.append(f"yıl sınırı yanlış: {_saat('2026-12-31T22:00:00')}")
    # ⚠️ KARŞILAŞTIRMA UTC'de KALMALI — başlamış mı sorusu ekran saatine
    # göre sorulursa 3 saatlik kayma filtreyi de bozar.
    import datetime as _d
    gelecek = (_d.datetime.now(_d.timezone.utc).replace(tzinfo=None)
               + _d.timedelta(hours=1)).isoformat(timespec="seconds")
    if basladi_mi({"kickoff": gelecek}):
        hata.append("1 saat sonraki maç başlamış sayıldı — karşılaştırma "
                    "UTC'den çıkmış olabilir")
    # 4) Fiş: maksimum kazanç bahis × oran
    k = {"tip": "master", "oran": 1.82, "durum": "acik", "bahis": 100.0,
         "ayaklar": [{"ev": "A", "dep": "B", "market": "1X2", "pick": "1",
                      "oran": 1.82, "kickoff": "2026-11-02T20:15:00",
                      "lig": "TR1", "kanit": True}]}
    h = fis(k)
    if "182,00 ₺" not in h:
        hata.append("maksimum kazanç yanlış hesaplandı")
    if "TEK MAÇ" not in h:
        hata.append("tek ayaklı kupon 'TEK MAÇ' demiyor")
    # 5) XSS: takım adı HTML olarak çalışmamalı
    k2 = dict(k)
    k2["ayaklar"] = [dict(k["ayaklar"][0], ev="<script>x</script>")]
    if "<script>" in fis(k2):
        hata.append("takım adı kaçırılmadan basıldı")
    # 6) Ölçüm fişin İÇİNDE olmamalı
    if "şans" in h.lower():
        hata.append("ölçüm fişin içine karışmış")
    # 7) Oran AŞAĞI yuvarlanmalı ve fişin aritmetiği tutmalı
    if kupon_orani(1.8172) != 1.81:
        hata.append(f"kupon oranı aşağı yuvarlanmadı: {kupon_orani(1.8172)}")
    if kupon_orani(1.829) != 1.82:
        hata.append("kupon oranı yukarı yuvarlandı — kazanç fazla görünür")
    k3 = dict(k, oran=1.8172)
    h3 = fis(k3)
    if "1,81" not in h3 or "181,00 ₺" not in h3:
        hata.append("fiş aritmetiği tutmuyor: ekrandaki oran × tutar "
                    "ekrandaki kazancı vermiyor")
    # 8) Kirli lig kodu 'ALL' basılmamalı
    k4 = dict(k, ayaklar=[dict(k["ayaklar"][0], lig="ALL")])
    if "ALL" in fis(k4):
        hata.append("lig kodu 'ALL' fişe basıldı — bilgi değil gürültü")
    # ── JOURNAL ve AJAN ADI (28.11.2026) ─────────────────────────
    j = journal({"gerekce": "ucuz ayak · kanıtlı ajan",
                 "sonuc_notu": "SONUÇ: KAYBETTI" + chr(10) +
                               "  x A-B 1X2/1 [ESIK]"})
    if "oynamadan önce" not in j or "oyundan sonra" not in j:
        hata.append("journal iki bölümü de göstermiyor")
    if "[ESIK]" not in j:
        hata.append("sonuç notundaki ajan adı kayboldu")
    if journal({}) != "":
        hata.append("boş journal yine de kutu çizdi")
    j2 = journal({"gerekce": "x"})
    if "oynamadan önce" not in j2 or "oyundan sonra" in j2:
        hata.append("sonuçsuz kuponda sonuç notu bölümü çıktı")
    if "<script>" in journal({"gerekce": "<script>x</script>"}):
        hata.append("journal metni kaçırılmadan basıldı")
    # ⚠️ Ayağı ÖNEREN AJAN fişte görünmeli — kaybı kimseye yazamazsak
    # aynı ajanın aynı pazarda tekrar kaybettiği görülemez.
    k7 = {"tip": "master", "oran": 1.30, "durum": "acik", "bahis": 100.0,
          "ayaklar": [dict(k["ayaklar"][0], ajan="KALKAN_V1")]}
    if "KALKAN" not in fis(k7):
        hata.append("ayağı öneren ajan fişte yazmıyor")

    # 9) CSS Türkçe büyük harfi bozmamalı
    if "text-transform:uppercase" in CSS:
        hata.append("CSS uppercase Türkçe'de bozuyor (dediği → DEDIĞI)")
    o = olcu_seridi({"sans": 0.5, "fiyat_sansi": 0.3, "ayaklar": []})
    if "DEDIĞI" in o or "DEDİĞİ" not in o:
        hata.append("ölçüm şeridi etiketi Türkçe değil")

    # ── BAŞLAMIŞ MAÇ (kullanıcı şikâyeti 15.11.2026) ─────────────
    gec = {"kickoff": "2020-01-01T12:00:00"}
    ger = {"kickoff": "2099-01-01T12:00:00"}
    if not basladi_mi(gec):
        hata.append("geçmiş maç başlamamış sayıldı")
    if basladi_mi(ger):
        hata.append("gelecek maç başlamış sayıldı")
    # ⚠️ Saati BİLİNMEYEN ayak oynanabilir sayılmamalı
    for bos in ({}, {"kickoff": None}, {"kickoff": ""}):
        if not basladi_mi(bos):
            hata.append(f"saati bilinmeyen ayak oynanabilir sayıldı: {bos}")
    # Tek ayağı bile başlamışsa kupon oynanamaz
    if oynanabilir({"ayaklar": [ger, gec]}):
        hata.append("bir ayağı başlamış kupon oynanabilir sayıldı")
    if not oynanabilir({"ayaklar": [ger, ger]}):
        hata.append("hepsi gelecekte olan kupon oynanamaz sayıldı")
    if oynanabilir({"ayaklar": []}):
        hata.append("ayaksız kupon oynanabilir sayıldı")
    # Fişte "başladı" rozeti görünmeli
    k5 = {"tip": "master", "oran": 1.50, "durum": "acik", "bahis": 100.0,
          "ayaklar": [dict(k["ayaklar"][0], kickoff="2020-01-01T12:00:00")]}
    if "başladı" not in fis(k5):
        hata.append("başlamış ayak fişte işaretlenmedi")
    # Sonuçlanmış ayakta sonuç rozeti kazanır, "başladı" yazmaz
    k6 = {"tip": "master", "oran": 1.50, "durum": "kazandi", "bahis": 100.0,
          "ayaklar": [dict(k["ayaklar"][0], kickoff="2020-01-01T12:00:00",
                           durum="won")]}
    if "başladı" in fis(k6):
        hata.append("sonuçlanmış ayakta 'başladı' yazıldı")

    # ── RİSK ROZETİ / ÖNCELİK (28.11.2026) ───────────────────────
    # ⚠️ Rozet ölçümle aynı şeyi söylemeli. Orta bant ROI −%38,4;
    # fişte "öncelikli" diye işaretlenirse kullanıcıyı ölçümün tam
    # tersine yönlendirir.
    az = dict(k, oran=1.30, sans=0.72)
    orta = dict(k, oran=1.80, sans=0.95)
    yuk = dict(k, oran=3.20, sans=0.99)
    if "ÖNCELİKLİ" not in fis(az):
        hata.append("az riskli + yüksek şanslı kupon işaretlenmedi")
    if "ÖNCELİKLİ" in fis(orta):
        hata.append("orta bant kupon ÖNCELİKLİ işaretlendi — ölçüme ters")
    if "ÖNCELİKLİ" in fis(yuk):
        hata.append("yüksek riskli kupon ÖNCELİKLİ işaretlendi")
    if "AZ RİSKLİ" not in fis(az):
        hata.append("risk sınıfı rozeti basılmadı")
    if "ORTA RİSKLİ" not in fis(orta):
        hata.append("orta sınıf rozeti basılmadı")
    return hata


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    h = kendi_testi()
    print("kendi testi:", "TEMİZ" if not h else f"{len(h)} sorun")
    for x in h:
        print("  ", x)
