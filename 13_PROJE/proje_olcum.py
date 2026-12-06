"""
PROJE ENDEKSLİ ÖLÇÜM — eski İnceleme / Çakışma / Kasa / OPUS 5'in yerine
========================================================================
Kullanıcı kararı (15.11.2026):
  "Analiz kısmına gerek yok, bunu proje özelinde odaklayacağız;
   ajan ve kupon düzeyinde yapmak lazım, proje endeksli."

Her tablo TEK soruya bağlı: plan tutuyor mu?

⚠️ BU SAYFANIN VAR OLMA SEBEBİ — ölçüldü (15.11.2026):
Ajan karnesini kupon AYAKLARINDAN saymak gözlem sayısını 6–9 kat şişiriyor.
Aynı bahis onlarca kupona giriyor. TEMKINLI_V1'in "59 ayağı" aslında 10
tekil bahis; üç kaybeden bahis 12, 13 ve 19 kuponda tekrarlanmış. Ayakla
ölçülen isabet %11,9 görünüyordu — tekil bahisle %30.
Bu yüzden ajan tablosu TEKİL BAHİS sayar ve tekrar katsayısını yazar.
"""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent
for _p in (str(KOK), str(KOK.parent / "02_VERI")):
    if _p not in sys.path:
        sys.path.append(_p)

import streamlit as st  # noqa: E402

import proje_veri as PV  # noqa: E402

# Kanıt eşiği kasa'dan okunur — burada ayrı bir sayı tutmak, aynı sistemde
# iki farklı "kanıtlandı" tanımı doğururdu.
try:
    from kasa import ASGARI_N
except Exception:
    ASGARI_N = 30


def _pc(v, b: int = 1) -> str:
    return f"{float(v or 0)*100:.{b}f}".replace(".", ",") + "%"


def _sy(v, b: int = 2) -> str:
    """Ondalık ayracı virgül — panelin geri kalanıyla aynı."""
    return f"{float(v or 0):.{b}f}".replace(".", ",")


def _bolum(ad: str, alt: str) -> str:
    """Sayfa bölüm ayracı — KUPON · MODEL · VERİ · AJAN.

    ⚠️ Kullanıcı (06.12.2026): "ölçümün adı bence analiz kupon vs. olur,
    model ve data agent bazında". Sayfa tek bir sayı ölçmüyor; dört ayrı
    soruyu ayrı ayrı inceliyor ve hangisinin hangisi olduğu belli olmalı:
      KUPON — sunulan ürün tuttu mu
      MODEL — söylediği şans doğru muydu
      VERİ  — kanıt gerçekte ne kadar sağlam
      AJAN  — hangi ayak taşıyor, hangisi kırıyor
    ⚠️ Etiketler BÜYÜK HARFLE elle yazılı; CSS text-transform Türkçe'de
    bozuyor ("veri" → "VERI", noktalı i büyük harfte İ olmalı).
    """
    return ("<div class='v2bolum'><span class='v2bolum-ad'>" + ad +
            "</span><span class='v2bolum-alt'>" + alt + "</span></div>")


def _tl2(v) -> str:
    return "{:,.0f}".format(float(v or 0)).replace(",", ".") + " ₺"


def _ipc(v, b: int = 1) -> str:
    """İşaretli yüzde, virgüllü."""
    return ("+" if float(v or 0) >= 0 else "−") + \
        f"{abs(float(v or 0))*100:.{b}f}".replace(".", ",") + "%"


# ── veri ──────────────────────────────────────────────────────────
def sekil_tablosu(c) -> list[dict]:
    """Kupon ŞEKLİ başına ölçüm — plan p'siyle karşılaştırmak için."""
    r = c.execute(
        "SELECT ayak, COUNT(*), "
        "       SUM(CASE WHEN durum='kazandi' THEN 1 ELSE 0 END), "
        "       AVG(oran), "
        "       SUM(CASE WHEN durum='kazandi' THEN oran-1 ELSE -1 END) "
        "FROM ferhan_kupon WHERE durum IN ('kazandi','kaybetti') "
        "GROUP BY ayak ORDER BY ayak").fetchall()
    out = []
    for ayak, n, kaz, oo, br in r:
        n, kaz = int(n), int(kaz or 0)
        out.append({"ayak": int(ayak), "n": n, "kazanan": kaz,
                    "p": kaz / n if n else 0.0,
                    "ort_oran": float(oo or 0),
                    "roi": (float(br or 0) / n) if n else 0.0})
    return out


def bant_tablosu(c) -> list[dict]:
    """HEDEF BANDINA göre ölçüm — kullanıcı kararı 15.11.2026.

    "Tekli maçlar var, eksiklik var... böyle bağımsız şekilde amaca hizmet
     etmiyorlar. Hedefi gerçekleştirmeye yönelik kuponlar üretilmeli."

    Şekil (1'li/2'li/3'lü) yanlış eksen: 1,10 oranlı bir tekli de, 1,39
    oranlı bir üçlü de planın 1,60-2,00 bandına hiç girmiyor. Asıl soru
    kuponun HEDEFE oturup oturmadığı.
    """
    out = []
    for ad, kos in (("hedef bandı ALTI (<1,60)", "oran < 1.60"),
                    ("HEDEF BANDI (1,60–2,00)",
                     "oran >= 1.60 AND oran <= 2.00"),
                    ("hedef bandı ÜSTÜ (>2,00)", "oran > 2.00")):
        r = c.execute(
            "SELECT COUNT(*), SUM(CASE WHEN durum='kazandi' THEN 1 ELSE 0 END), "
            "       AVG(oran), AVG(ayak), "
            "       SUM(CASE WHEN durum='kazandi' THEN oran-1 ELSE -1 END) "
            "FROM ferhan_kupon WHERE durum IN ('kazandi','kaybetti') "
            f"AND {kos}").fetchone()
        n = int(r[0] or 0)
        if not n:
            continue
        out.append({"ad": ad, "n": n, "p": int(r[1] or 0) / n,
                    "ort_oran": float(r[2] or 0), "ort_ayak": float(r[3] or 0),
                    "roi": float(r[4] or 0) / n,
                    "hedef": "HEDEF" in ad})
    return out


def ajan_tablosu(c) -> list[dict]:
    """Ajan başına TEKİL bahis karnesi — ayak değil, bahis sayılır."""
    r = c.execute(
        "SELECT a.ajan, COUNT(*), COUNT(DISTINCT a.bet_id) "
        "FROM ferhan_kupon_ayak a "
        "JOIN paper_bets b ON CAST(b.bet_id AS TEXT) = a.bet_id "
        "WHERE b.status IN ('won','lost') AND a.ajan IS NOT NULL "
        "GROUP BY a.ajan").fetchall()
    out = []
    for ajan, ayak, tekil in r:
        t = c.execute(
            "SELECT COUNT(*), SUM(CASE WHEN b.status='won' THEN 1 ELSE 0 END), "
            "       AVG(b.odds) "
            "FROM (SELECT DISTINCT bet_id FROM ferhan_kupon_ayak "
            "      WHERE ajan = ?) d "
            "JOIN paper_bets b ON CAST(b.bet_id AS TEXT) = d.bet_id "
            "WHERE b.status IN ('won','lost')", (ajan,)).fetchone()
        n, kaz, oo = int(t[0] or 0), int(t[1] or 0), float(t[2] or 0)
        if not n:
            continue
        ima = (1.0 / oo) if oo > 1 else 0.0
        out.append({"ajan": str(ajan), "ayak": int(ayak),
                    "tekil": int(tekil), "tekrar": ayak / max(int(tekil), 1),
                    "n": n, "kazanan": kaz, "p": kaz / n,
                    "ort_oran": oo, "ima": ima, "fark": (kaz / n) - ima})
    out.sort(key=lambda x: -x["n"])
    return out


def yogunlasma(c, en_cok: int = 8) -> list[dict]:
    """Tek bahis kaç kuponda? Yoğunlaşma riski burada görünür."""
    r = c.execute(
        "SELECT a.bet_id, COUNT(*) k, MIN(b.home_team), MIN(b.away_team), "
        "       MIN(b.market), MIN(b.odds), MIN(b.status) "
        "FROM ferhan_kupon_ayak a "
        "JOIN paper_bets b ON CAST(b.bet_id AS TEXT) = a.bet_id "
        "GROUP BY a.bet_id ORDER BY k DESC LIMIT ?", (en_cok,)).fetchall()
    return [{"kupon": int(x[1]), "ev": x[2], "dep": x[3], "market": x[4],
             "oran": float(x[5] or 0), "durum": x[6]} for x in r]


# ── sayfa ─────────────────────────────────────────────────────────
def veri_karnesi(c) -> dict:
    """KANIT NE KADAR SAĞLAM — sayının kendisi değil, dayandığı veri.

    ⚠️ Bu bölüm bugün (06.12.2026) bir hatadan doğdu: ölçüm ayak sayınca
    kanıt 4,6 kat şişti ve kanıtlanmamış bir fark z=−3,8 diye raporlandı.
    Şişmeyi sayfada GÖRÜNÜR tutmazsak aynı hata sessizce tekrar eder.
    Üç şey kanıtı olduğundan güçlü gösterir:
      · aynı BAHSİN birçok kuponda tekrarı (gözlem bağımsız değil),
      · aynı GÜNE yığılma (bir kötü gün bütün kuponları birden vurur),
      · eksik alan (kickoff · lig) — süzgeçler sessizce yanlış çalışır.
    """
    r = c.execute(
        "SELECT COUNT(*), COUNT(DISTINCT bet_id), "
        "       COUNT(DISTINCT kupon_id), "
        "       SUM(CASE WHEN kickoff IS NULL OR kickoff = '' THEN 1 ELSE 0 END), "
        # ⚠️ date() DEĞİL substr(): SQLite date('2026-12-06T19:30:00Z')
        # metni kabul eder, PostgreSQL etmez. substr iki motorda da aynı.
        "       COUNT(DISTINCT substr(kickoff, 1, 10)), "
        "       SUM(CASE WHEN sonuc IS NULL THEN 1 ELSE 0 END) "
        "FROM ferhan_kupon_ayak").fetchone()
    ayak, tekil, kupon, kosuz, gun, donmamis = [int(x or 0) for x in r]
    kapali = c.execute(
        "SELECT COUNT(*) FROM ferhan_kupon_ayak a "
        "JOIN ferhan_kupon k ON k.kupon_id = a.kupon_id "
        "WHERE k.durum IN ('kazandi','kaybetti','iptal') "
        "AND a.sonuc IS NULL").fetchone()[0]
    lig = c.execute(
        "SELECT SUM(CASE WHEN b.league IS NULL OR b.league IN ('','ALL') "
        "            THEN 1 ELSE 0 END), COUNT(*) "
        "FROM ferhan_kupon_ayak a "
        "JOIN paper_bets b ON CAST(b.bet_id AS TEXT) = a.bet_id").fetchone()
    ligsiz, ligtop = int((lig[0] or 0)), int((lig[1] or 0))
    return {"ayak": ayak, "tekil": tekil, "kupon": kupon,
            "tekrar": (ayak / tekil) if tekil else 0.0,
            "kupon_bahis": (kupon / tekil) if tekil else 0.0,
            "gun": gun, "kickoffsuz": kosuz,
            "donmamis": int(donmamis or 0), "kapali_eksik": int(kapali or 0),
            "ligsiz_oran": (ligsiz / ligtop) if ligtop else 0.0}


def olcum(sayfa_basligi):
    try:
        import db
        import ferhan_kupon as FK
        c = db.connect()
        try:
            FK.kur(c)
            sekil = sekil_tablosu(c)
            bant = bant_tablosu(c)
            ajan = ajan_tablosu(c)
            yog = yogunlasma(c)
            # Kalibrasyon — eski "Kuponlar Ferhan" sayfasından taşındı
            # (sayfa 15.11.2026'da kaldırıldı; üretim tarafı defterle
            # çakışıyordu, kalibrasyon ise başka hiçbir yerde yoktu).
            kal = FK.karne(c)
        finally:
            c.close()
    except Exception as e:
        st.markdown(f"<div class='v2bos'>Ölçüm okunamadı: "
                    f"{type(e).__name__}: {e}</div>", unsafe_allow_html=True)
        return

    tn = sum(x["n"] for x in sekil)
    tk = sum(x["kazanan"] for x in sekil)
    tp = (tk / tn) if tn else 0.0
    troi = (sum(x["roi"] * x["n"] for x in sekil) / tn) if tn else 0.0
    sayfa_basligi(
        "Proje · Analiz",
        "Kupon · model · veri · ajan düzeyinde analiz — proje endeksli.",
        [{"ad": "Sonuçlanmış kupon", "deger": str(tn)},
         {"ad": "Ölçülen p", "deger": _pc(tp),
          "cls": "ps" if tp >= PV.PLAN_P else "ng"},
         {"ad": "Plan p", "deger": _pc(PV.PLAN_P, 0)},
         {"ad": "ROI", "deger": _pc(troi),
          "cls": "ps" if troi >= 0 else "ng"}])
    if not tn:
        st.markdown("<div class='v2bos'>Henüz sonuçlanmış kupon yok.</div>",
                    unsafe_allow_html=True)
        return

    st.markdown(_bolum("KUPON", "sunulan ürün tuttu mu — oynansa da "
                                "oynanmasa da"), unsafe_allow_html=True)

    # ══════════════════════════════════════════════════════════════
    # HİPOTEZ ÖLÇÜMÜ — "oynasaydık tutar mıydı"
    # ══════════════════════════════════════════════════════════════
    # Kullanıcı (06.12.2026): "Ben oynasam da oynamasam da bu kuponu
    # oynasaydık tutar mıydı tutmaz mıydı? Bunu ölçüp geleceğe veri
    # taşımak için ajanlarda maç bazlı tuttuğumuzu kupon için yapacağız."
    #
    # ⚠️ İKİ SAYI AYRI DURUR. Defterde 1300+ kapanmış kupon var; elle
    # "oynandı" işaretlenen bir elin parmağı kadar. Ölçümü işarete
    # bağlamak kanıtı binden dörde düşürür; para hesabını hepsine yaymak
    # ise hayalî muhasebe olur. Sol sütun ÖLÇÜM, sağ sütun MUHASEBE.
    try:
        import kupon_sinif as _KS2
        import db as _d2
        _c2 = _d2.connect()
        try:
            hk = _KS2.hipotez_karnesi(_c2)
            nt = _KS2.neden_tutmadi(_c2)
        finally:
            _c2.close()
        ileri_tarih = _KS2.ILERI_TARIH
    except Exception as _e2:
        hk, nt, ileri_tarih = None, None, ""
        st.markdown(f"<div class='v2bos'>Hipotez/analiz okunamadı: "
                    f"{type(_e2).__name__}: {_e2}</div>",
                    unsafe_allow_html=True)


    if hk and hk["hipotez"].get("n"):
        H = hk["hipotez"]
        I = hk.get("hipotez_ileri") or {}
        P = hk["para"]
        st.markdown("#### Oynasaydık tutar mıydı · hipotez ölçümü")
        st.markdown(
            "<div class='v2not'>Aşağıdaki sol blok <b>oynanmış olup "
            "olmamasına bakmaz</b>: defterde kapanan her kupon, standart "
            "100 ₺ bahisle oynanmış sayılıp ölçülür. Ajanlarda maç bazında "
            "tutulan kaydın kupon karşılığı budur. Sağ blok yalnız elle "
            "“oynandı” işaretlenenlerin gerçek parasıdır — ikisi "
            "karıştırılmamalı.</div>", unsafe_allow_html=True)
        kz = "ps" if H["roi"] >= 0 else "ng"
        iz = "ps" if (I.get("roi") or 0) >= 0 else "ng"
        pz = "ps" if P["roi"] >= 0 else "ng"
        st.markdown(
            "<table class='v2tbl'><thead><tr><th>ölçüm</th><th>kupon</th>"
            "<th>isabet</th><th>başabaş</th><th>fark</th><th>z</th>"
            "<th>ROI</th></tr></thead><tbody>"
            "<tr><td><b>OYNANMASA DA ÖLÇÜLDÜ</b><br>"
            "<span class='v2kck'>kapanan her kupon · 100 ₺ standart</span>"
            "</td><td><b>" + str(H["n"]) + "</b></td><td>"
            + _pc(H["isabet"]) + "</td><td>" + _pc(H["basabas"])
            + "</td><td class='" + ("ps" if H["fark"] >= 0 else "ng") + "'>"
            + f"{H['fark']*100:+.1f}".replace(".", ",") + "p</td><td>"
            + f"{H['z']:+.2f}".replace(".", ",") + "</td><td class='" + kz
            + "'>" + _ipc(H["roi"]) + "</td></tr>"
            + ("<tr><td>— bunun ileri ölçümü<br><span class='v2kck'>"
               + str(ileri_tarih) + " sonrası üretilenler</span></td><td>"
               + str(I.get("n") or 0) + "</td><td>"
               + _pc(I.get("isabet") or 0) + "</td><td>"
               + _pc(I.get("basabas") or 0) + "</td><td class='"
               + ("ps" if (I.get("fark") or 0) >= 0 else "ng") + "'>"
               + f"{(I.get('fark') or 0)*100:+.1f}".replace(".", ",")
               + "p</td><td>"
               + f"{(I.get('z') or 0):+.2f}".replace(".", ",")
               + "</td><td class='" + iz + "'>"
               + _ipc(I.get("roi") or 0) + "</td></tr>" if I.get("n") else "")
            + "<tr><td><b>GERÇEKTEN OYNANDI</b><br><span class='v2kck'>"
            "elle işaretlenen · gerçek para</span></td><td>"
            + str(P["n"]) + "</td><td colspan='4'>yatan "
            + _tl2(P["yatan"]) + " · dönen " + _tl2(P["donen"])
            + " · kâr " + _tl2(P["kar"]) + "</td><td class='" + pz + "'>"
            + _ipc(P["roi"]) + "</td></tr>"
            "</tbody></table>", unsafe_allow_html=True)

    # ══════════════════════════════════════════════════════════════
    # KUPONLAR · KAZANAN · KAYBEDEN · BEKLEYEN  (iddaa düzeni)
    # ══════════════════════════════════════════════════════════════
    # Kullanıcı (06.12.2026): "sonuçlananları Kazanan Kaybeden Bekleyen
    # olarak tutmalısın iddaa gibi; oradaki sistemi buraya taşımaya ve
    # ÖLÇÜLEBİLİR hale getirmeye çalışıyorum."
    #
    # ⚠️ iddaa'nın "Kuponlarım"ı bu üç sekmedir; fark şu: orada yalnız
    # OYNADIĞIN kupon listelenir, burada SUNULAN her kupon listelenir.
    # Oynanmamış kupon da kazanır ya da kaybeder — ölçüm o yüzden
    # oynamaya bağlı değil. "Bekleyen" sekmesi iddaa'daki gibi hâlâ
    # koşan kuponu gösterir; ayakların hangisi şimdiden tutmuş/kaçmış
    # kartta görünür.
    st.markdown("#### Kuponlar · kazanan · kaybeden · bekleyen")
    try:
        import db as _d3
        import ferhan_kupon as _FK3
        import kupon_fisi as _KF3
        _c3 = _d3.connect()
        try:
            _say = {d: n for d, n in _c3.execute(
                "SELECT durum, COUNT(*) FROM ferhan_kupon "
                "GROUP BY durum").fetchall()}
            # Sicil BİR KEZ hesaplanır; kart başına sorgulamak aynı
            # taramayı onlarca kez tekrarlardı.
            _sicil = _FK3._ayak_sicili(_c3)
            _grup = {}
            for _ad, _durum, _sira in (
                    ("kazanan", "kazandi", "sonuc_ts DESC"),
                    ("kaybeden", "kaybetti", "sonuc_ts DESC"),
                    ("bekleyen", "acik", "uretim_ts DESC")):
                _ids = _c3.execute(
                    "SELECT kupon_id FROM ferhan_kupon WHERE durum = ? "
                    "ORDER BY " + _sira + ", uretim_ts DESC LIMIT 8",
                    (_durum,)).fetchall()
                _grup[_ad] = [_FK3.kupon_karti(r[0], conn=_c3, sicil=_sicil)
                              for r in _ids]
        finally:
            _c3.close()
    except Exception as _e3:
        _grup, _say = None, {}
        st.markdown(f"<div class='v2bos'>Kuponlar okunamadı: "
                    f"{type(_e3).__name__}: {_e3}</div>",
                    unsafe_allow_html=True)
    if _grup:
        st.markdown(_KF3.CSS, unsafe_allow_html=True)
        st.markdown(
            "<div class='v2not'>iddaa'daki “Kuponlarım” düzeni, tek farkla: "
            "orada yalnız <b>oynadığın</b> kupon listelenir, burada "
            "<b>sunulan her kupon</b>. Oynanmamış kupon da kazanır ya da "
            "kaybeder — sayılar standart 100 ₺ ile hesaplanan "
            "<b>hipotez</b>, gerçek para kartın altında ayrıca yazıyor."
            "</div>", unsafe_allow_html=True)
        _kz = int(_say.get("kazandi", 0))
        _kb = int(_say.get("kaybetti", 0))
        _ac = int(_say.get("acik", 0))
        _ip = int(_say.get("iptal", 0))
        _etiket = [f"Kazanan · {_kz}", f"Kaybeden · {_kb}",
                   f"Bekleyen · {_ac}"]
        _sek = st.tabs(_etiket)
        for _t, _ad in zip(_sek, ("kazanan", "kaybeden", "bekleyen")):
            with _t:
                _L = _grup.get(_ad) or []
                if not _L:
                    st.markdown(f"<div class='v2bos'>Bu durumda kupon yok."
                                f"</div>", unsafe_allow_html=True)
                    continue
                st.markdown(
                    f"<div class='sb' style='margin:0 0 var(--s2);'>"
                    f"son {len(_L)} kupon gösteriliyor</div>",
                    unsafe_allow_html=True)
                for _kk in _L:
                    st.markdown(_KF3.kart(_kk), unsafe_allow_html=True)
        if _ip:
            st.markdown(f"<div class='sb'>Ayrıca {_ip} iptal kupon var "
                        f"(ayakları void; bahis geri döndüğü için karneye "
                        f"girmez).</div>", unsafe_allow_html=True)

    st.markdown(_bolum("MODEL", "söylediği şans doğru muydu — ve "
                                "kuponu ne bitirdi"), unsafe_allow_html=True)

    # ══════════════════════════════════════════════════════════════
    # NİYE TUTMADI — tek kuponun notu hikâye, toplamı DERS
    # ══════════════════════════════════════════════════════════════
    if nt and nt.get("ayak"):
        st.markdown("#### Niye tutmadı · kuponu bitiren ayaklar")
        st.markdown(
            "<div class='v2not'><b>Çarpan</b> = ölçülen isabet × ortalama "
            "oran. Kupon beklenen getirisi ayak çarpanlarının çarpımı "
            "olduğu için <b>1'in altındaki ayak kuponu matematiksel olarak "
            "aşağı çeker</b> — isabeti %90 olsa bile. “öldürdüğü”, o ayağın "
            "kaybettiği için kapanan kupon sayısıdır.<br>"
            "⚠️ <b>n tekil bahistir, ayak değil.</b> Aynı bahis birçok "
            "kuponda tekrar eder (defterde 4,6 kat); ayakla saymak kanıtı "
            "kat kat şişirir ve kanıtlanmamış farkı güçlü gösterir."
            "</div>", unsafe_allow_html=True)
        gov = ("<table class='v2tbl'><thead><tr><th>ajan</th><th>pazar</th>"
               "<th>n</th><th>tekrar</th><th>isabet</th><th>fiyatın imâsı"
               "</th><th>z</th><th>çarpan</th><th>öldürdüğü</th></tr>"
               "</thead><tbody>")
        for x in nt["ayak"][:14]:
            cs = "ps" if x["carpan"] >= 1.0 else "ng"
            pz_, sc_ = x["market"], x["pick"]
            gov += ("<tr><td>" + x["ajan"].rsplit("_", 1)[0] + "</td><td>"
                    + pz_ + " · <b>" + sc_ + "</b></td><td>"
                    + str(x["tekil_n"]) + ("" if x["yeterli"]
                                           else " <i>az</i>")
                    + "</td><td>" + _sy(x["tekrar"], 1) + "×</td><td>"
                    + _pc(x["isabet"]) + "</td><td>" + _pc(x["ima"])
                    + "</td><td class='" + ("ps" if x["z"] >= 0 else "ng")
                    + "'>" + f"{x['z']:+.2f}".replace(".", ",")
                    + "</td><td class='" + cs + "'><b>"
                    + _sy(x["carpan"], 3) + "</b></td><td>"
                    + str(x["oldurdu"]) + "</td></tr>")
        st.markdown(gov + "</tbody></table>", unsafe_allow_html=True)

        st.markdown("###### Pazar düzeyi — ajandan bağımsız")
        gov = ("<table class='v2tbl'><thead><tr><th>pazar</th><th>n</th>"
               "<th>isabet</th><th>fiyatın imâsı</th><th>z</th>"
               "<th>çarpan</th><th>öldürdüğü</th></tr></thead><tbody>")
        for x in nt["pazar"]:
            cs = "ps" if x["carpan"] >= 1.0 else "ng"
            gov += ("<tr><td>" + x["market"] + " · <b>" + x["pick"]
                    + "</b></td><td>" + str(x["tekil_n"]) + "</td><td>"
                    + _pc(x["isabet"]) + "</td><td>" + _pc(x["ima"])
                    + "</td><td class='" + ("ps" if x["z"] >= 0 else "ng")
                    + "'>" + f"{x['z']:+.2f}".replace(".", ",")
                    + "</td><td class='" + cs + "'><b>"
                    + _sy(x["carpan"], 3) + "</b></td><td>"
                    + str(x["oldurdu"]) + "</td></tr>")
        st.markdown(gov + "</tbody></table>", unsafe_allow_html=True)
        kd = nt.get("kirik_dagilimi") or []
        if kd:
            st.markdown(
                "<div class='v2not'>Kaybeden kuponlar kaç ayaktan gitti: "
                + " · ".join(f"<b>{d['kirik']} ayak</b> {d['kupon']} kupon"
                             for d in kd)
                + ". Çoğunun tek ayaktan gitmesi “bir adım kalmış” demek "
                "değil — çok ayaklı kuponun olağan davranışı budur."
                "</div>", unsafe_allow_html=True)

    # ── 0 · KUPON DEFTERİ KARNESİ — ölçüm birimi KUPON
    # ⚠️ Kullanıcı (28.11.2026): "tek tek maçları merak etmiyorum artık;
    # kupon seviyesinde ölçüyorum, çünkü esas değeri yaratan, kupon
    # işlemine 1 adım kala olan sürecin çıktısı."
    try:
        import db as _d
        import kupon_sinif as KS
        _c = _d.connect()
        try:
            dk = KS.defter_karnesi(_c)
        finally:
            _c.close()
    except Exception as _e:
        dk = None
    if dk and dk["toplam"]["n"]:
        def _sat(ad, v, kalin=False):
            ks = "ps" if v["roi"] >= 0 else "ng"
            a = ("<b>" + ad + "</b>") if kalin else ad
            return ("<tr><td>" + a + "</td><td>" + str(v["n"]) + "</td><td>"
                    + _pc(v["isabet"]) + "</td><td>" + _pc(v["basabas"])
                    + "</td><td class='" + ("ps" if v["fark"] >= 0 else "ng")
                    + "'>" + f"{v['fark']*100:+.1f}".replace(".", ",")
                    + "p</td><td>" + _sy(v["ort_oran"]) + "</td><td class='"
                    + ks + "'>" + _ipc(v["roi"]) + "</td></tr>")
        bas = ("<table class='v2tbl'><thead><tr><th>grup</th><th>n</th>"
               "<th>isabet</th><th>başabaş</th><th>fark</th>"
               "<th>ort. oran</th><th>ROI</th></tr></thead><tbody>")
        gov = bas
        for s_, v in sorted(dk["risk"].items(),
                            key=lambda x: -x[1]["roi"]):
            gov += _sat(KS.SINIF_ETIKET.get(s_, s_), v, True)
        for a, v in sorted(dk["sekil"].items()):
            gov += _sat(f"{a} ayak", v)
        gov += "</tbody></table>"
        # Üretici bazında: hangi ürün ne veriyor
        gov2 = bas.replace("<th>grup</th>", "<th>üretici</th>")
        _TIPAD = {"master": "master (1,60–2,00 merdiveni)",
                  "saglam": "sağlam (1,25–1,45 merdiveni)",
                  "normal": "normal (emekli · şekil odaklı)",
                  "canli": "canlı"}
        for t_, v in sorted(dk.get("tip", {}).items(),
                            key=lambda x: -x[1]["roi"]):
            gov2 += _sat(_TIPAD.get(t_, t_), v)
        gov2 += "</tbody></table>"
        st.markdown(
            "<div class='v2card'><div class='v2head'><h2>Kupon defteri "
            "karnesi</h2><div class='hint'>ölçüm birimi KUPON</div></div>"
            "<div class='v2body'>" + gov +
            "<div class='dq' style='margin-top:var(--s3);'>"
            "<b>Risk sınıfı şekilden daha belirleyici.</b> Az riskli "
            "kuponlar kaç ayaklı olursa olsun başabaşa yakın; orta bant "
            "hangi şekilde olursa olsun çok daha kötü.<br>"
            "<b>başabaş</b> = kuponun oranının gerektirdiği isabet "
            "(1/oran). Fark artıysa kupon fiyatından iyi tutmuş demektir."
            "<br>⚠️ Hiçbir sınıf artıda değil; <b>az riskli</b> yalnızca "
            "en az kaybettiren sınıf. Fişteki ★ işareti bunu söyler, "
            "'kazandırır' demez.</div></div></div>", unsafe_allow_html=True)
        st.markdown(
            "<div class='v2card'><div class='v2head'><h2>Üretici bazında"
            "</h2><div class='hint'>hangi ürün ne veriyor</div></div>"
            "<div class='v2body'>" + gov2 + "</div></div>",
            unsafe_allow_html=True)
        # ⚠️ İLERİ ÖLÇÜM — dürüstlük sayacı
        _in = dk.get("ileri_n", 0)
        _il = dk.get("ileri", {})
        if _in:
            g3 = bas
            for s_, v in sorted(_il.items(), key=lambda x: -x[1]["roi"]):
                g3 += _sat(KS.SINIF_ETIKET.get(s_, s_), v, True)
            g3 += "</tbody></table>"
            ek = g3
        else:
            ek = ("<div class='v2bos'>Henüz ileri ölçüme giren sonuçlanmış "
                  "kupon yok. İlk sonuçlar geldikçe burası dolacak.</div>")
        st.markdown(
            "<div class='v2card'><div class='v2head'><h2>İleri ölçüm</h2>"
            "<div class='hint'>" + str(dk.get("ileri_tarih", "")) +
            " sonrası · " + str(_in) + " kupon</div></div>"
            "<div class='v2body'>" + ek +
            "<div class='dq' style='margin-top:var(--s3);'>"
            "<b>Yukarıdaki tablolar iç örneklemdir.</b> Risk sınıfının "
            "sınırları (1,50 · 2,20) bu veriye bakılarak seçildi; kuralı "
            "bulduğun veriyle kuralı sınamak, kuralı her zaman iyi "
            "gösterir.<br>Gerçek sınav <b>" +
            str(dk.get("ileri_tarih", "")) + "</b> sonrası üretilen "
            "kuponlardır. Az riskli sınıf orada da başabaşa yakın "
            "çıkarsa bulgu ayakta demektir; çıkmazsa kural veriye "
            "uydurulmuş demektir.</div></div></div>",
            unsafe_allow_html=True)

    # ── 1 · HEDEF BANDI (asıl eksen)
    bantta = sum(x["n"] for x in bant if x["hedef"])
    gov = ("<table class='v2tbl'><thead><tr><th>bant</th><th>n</th>"
           "<th>pay</th><th>isabet</th><th>ort. oran</th><th>ort. ayak</th>"
           "<th>ROI</th></tr></thead><tbody>")
    for x in bant:
        ks = "ps" if x["roi"] >= 0 else "ng"
        ad = ("<b>" + x["ad"] + "</b>") if x["hedef"] else x["ad"]
        gov += ("<tr><td>" + ad + "</td><td>" + str(x["n"]) + "</td><td>"
                + _pc(x["n"] / tn, 0) + "</td><td>" + _pc(x["p"])
                + "</td><td>" + _sy(x["ort_oran"]) + "</td><td>"
                + _sy(x["ort_ayak"], 1) + "</td><td class='" + ks + "'>"
                + _ipc(x["roi"]) + "</td></tr>")
    gov += "</tbody></table>"
    st.markdown(
        "<div class='v2card'><div class='v2head'><h2>Hedef bandı</h2>"
        "<div class='hint'>kupon hedefe oturuyor mu</div></div>"
        "<div class='v2body'>" + gov +
        "<div class='dq' style='margin-top:var(--s3);'>"
        "Sonuçlanmış " + str(tn) + " kuponun yalnız <b>" + str(bantta)
        + "'i</b> (" + _pc(bantta / tn, 0) + ") planın 1,60–2,00 bandında. "
        "Gerisi hedefe hiç yaklaşmıyor — ne kadar isabetli olursa olsun "
        "plandaki getiriyi döndüremez.<br>"
        "<b>Sebebi ölçüldü:</b> üretici hedefe değil ŞEKLE bakıyordu "
        "(1'li, 2'li, 3'lü). 15.11.2026'da hedef odaklı üretime geçildi: "
        "artık hedef sürücü, kaç ayak gerekiyorsa o kadar ayak kuruluyor. "
        "Aşağıdaki şekil tablosu eski rejimin kaydıdır."
        "</div></div></div>", unsafe_allow_html=True)

    # ── 2 · KUPON ŞEKLİ
    gov = ("<table class='v2tbl'><thead><tr><th>şekil</th><th>n</th>"
           "<th>isabet</th><th>ort. oran</th><th>ROI</th>"
           "<th>plan p=%90</th></tr></thead><tbody>")
    for x in sekil:
        tut = x["p"] >= PV.PLAN_P
        ks = "ps" if x["roi"] >= 0 else "ng"
        gov += ("<tr><td><b>" + str(x["ayak"]) + " ayak</b></td><td>"
                + str(x["n"]) + "</td><td>" + _pc(x["p"]) + "</td><td>"
                + _sy(x["ort_oran"]) + "</td><td class='" + ks + "'>"
                + _ipc(x["roi"]) + "</td><td class='"
                + ("ps" if tut else "ng") + "'>"
                + ("tutuyor" if tut else "tutmuyor") + "</td></tr>")
    gov += "</tbody></table>"
    st.markdown(
        "<div class='v2card'><div class='v2head'><h2>Kupon şekli</h2>"
        "<div class='hint'>hangi şekil plana yaklaşıyor</div></div>"
        "<div class='v2body'>" + gov +
        "<div class='sb' style='margin-top:var(--s3);'>Plan tek bir şekil "
        "varsayıyor: p=%90 · oran 1,80. Bir şeklin planı yürütebilmesi için "
        "isabetin ve oranın AYNI ANDA o seviyeye çıkması gerekir; yüksek "
        "isabet düşük oranla gelirse hedefi döndürmez.</div></div></div>",
        unsafe_allow_html=True)

    st.markdown(_bolum("VERİ", "kanıt gerçekte ne kadar sağlam"),
                unsafe_allow_html=True)
    try:
        import db as _d4
        _c4 = _d4.connect()
        try:
            vk = veri_karnesi(_c4)
        finally:
            _c4.close()
    except Exception as _e4:
        # ⚠️ YUTMA YOK. İlk yazımda burada çıplak `except: vk = None`
        # vardı; PostgreSQL hatası yüzünden bölüm canlıda sessizce boş
        # kaldı ve kimse fark etmedi. Hata görünmeyince bölüm "veri yok"
        # sanılıyor — oysa kod kırık.
        vk = None
        st.markdown(f"<div class='v2bos'>Veri karnesi okunamadı: "
                    f"{type(_e4).__name__}: {_e4}</div>",
                    unsafe_allow_html=True)
    if vk:
        def _sat(ad, deger, aciklama, kotu=False):
            return ("<tr><td>" + ad + "</td><td class='"
                    + ("ng" if kotu else "") + "'><b>" + deger
                    + "</b></td><td style='opacity:.7;'>" + aciklama
                    + "</td></tr>")
        gov = ("<table class='v2tbl'><thead><tr><th>ölçü</th><th>değer</th>"
               "<th>ne demek</th></tr></thead><tbody>")
        gov += _sat("Kupon ayağı", str(vk["ayak"]),
                    "defterdeki toplam ayak satırı")
        gov += _sat("TEKİL bahis", str(vk["tekil"]),
                    "bağımsız gözlem sayısı — kanıt BUDUR")
        gov += _sat("Tekrar katı", _sy(vk["tekrar"], 1) + "×",
                    "aynı bahis ortalama kaç ayağa girmiş; ayakla saymak "
                    "kanıtı bu kat kadar şişirir",
                    kotu=vk["tekrar"] >= 3.0)
        gov += _sat("Kupon / tekil bahis", _sy(vk["kupon_bahis"], 1) + "×",
                    "kuponlar ne kadar ortak ayak paylaşıyor; yüksekse "
                    "kuponlar birbirinden bağımsız değildir",
                    kotu=vk["kupon_bahis"] >= 2.0)
        gov += _sat("Farklı maç günü", str(vk["gun"]),
                    "kanıt kaç güne yayılmış; az günse tek kötü gün "
                    "bütün karneyi taşır")
        gov += _sat("Sonucu donmamış ayak", str(vk["kapali_eksik"]),
                    "kapanmış kuponda sonucu yazılmamış ayak — 0 olmalı",
                    kotu=vk["kapali_eksik"] > 0)
        gov += _sat("Kickoff'u boş ayak", str(vk["kickoffsuz"]),
                    "saati bilinmeyen ayak; 'maçı başladı mı' süzgeci "
                    "bunları oynanamaz sayar",
                    kotu=vk["kickoffsuz"] > 0)
        gov += _sat("Lig kodu eksik", _pc(vk["ligsiz_oran"], 0),
                    "ligi boş ya da 'ALL' olan ayak oranı; lig bazlı "
                    "her süzgeç bu oranda kör",
                    kotu=vk["ligsiz_oran"] >= 0.30)
        st.markdown(
            "<div class='v2card'><div class='v2head'><h2>Kanıtın sağlamlığı"
            "</h2><div class='hint'>sayı değil, sayının dayandığı veri</div>"
            "</div><div class='v2body'>" + gov + "</tbody></table>"
            "<div class='dq' style='margin-top:var(--s3);'>"
            "<b>Neden burada:</b> 06.12.2026'da ölçüm ayak sayıyordu; aynı "
            "bahis birçok kuponda tekrar ettiği için kanıt " 
            + _sy(vk["tekrar"], 1) + " kat şişmiş, kanıtlanmamış bir fark "
            "güçlü gibi raporlanmıştı. Şişme görünür durursa hata sessizce "
            "tekrar edemez.</div></div></div>", unsafe_allow_html=True)

    st.markdown(_bolum("AJAN", "hangi ayak taşıyor, hangisi kırıyor"),
                unsafe_allow_html=True)

    # ── 3 · AJAN DÜZEYİ
    gov = ("<table class='v2tbl'><thead><tr><th>ajan</th><th>ayak</th>"
           "<th>TEKİL bahis</th><th>tekrar</th><th>tekil isabet</th>"
           "<th>ort. oran</th><th>fiyatın ima ettiği</th><th>fark</th>"
           "</tr></thead><tbody>")
    for x in ajan:
        gov += ("<tr><td><b>" + x["ajan"].rsplit("_", 1)[0] + "</b></td>"
                "<td style='opacity:.55;'>" + str(x["ayak"]) + "</td>"
                "<td><b>" + str(x["n"]) + "</b></td><td>"
                + _sy(x["tekrar"], 1) + "×</td><td>" + _pc(x["p"], 0)
                + "</td><td>" + _sy(x["ort_oran"]) + "</td><td>"
                + _pc(x["ima"], 0) + "</td><td class='"
                + ("ps" if x["fark"] >= 0 else "ng") + "'>"
                + f"{x['fark']*100:+.0f}" + "p</td></tr>")
    gov += "</tbody></table>"
    st.markdown(
        "<div class='v2card'><div class='v2head'><h2>Ajan düzeyi</h2>"
        "<div class='hint'>tekil bahis — ayak değil</div></div>"
        "<div class='v2body'>" + gov +
        "<div class='dq' style='margin-top:var(--s3);'>"
        "<b>Ayak sütunu kanıt sayısı DEĞİL.</b> Aynı bahis onlarca kupona "
        "giriyor; tekrar katsayısı çoğu ajanda 6–9×. Ayakla ölçülen isabet "
        "tek bir bahsin kaderini defalarca sayar ve ajanı olduğundan iyi ya "
        "da kötü gösterir. <b>Tekil bahis</b> sütunu gerçek gözlem "
        "sayısıdır — ve çoğu ajanda hâlâ " + str(ASGARI_N) + "'un "
        "altında, yani kanıtlanmış sayılmaz.<br>"
        "<b>Fark</b> = tekil isabet − fiyatın ima ettiği olasılık. İma "
        "edilen olasılık marj içerdiği için nötr nokta sıfır değil, eksi "
        "birkaç puandır.</div></div></div>", unsafe_allow_html=True)

    # ── 4 · KALİBRASYON — "şans %60 dedim, %60'ı tuttu mu?"
    sat = [x for x in (kal.get("satirlar") or []) if x["n"]]
    if sat:
        nt = sum(x["n"] for x in sat)
        soy = sum(x["soylenen"] * x["n"] for x in sat) / nt
        ger = sum(x["gercek"] * x["n"] for x in sat) / nt
        gov = ("<table class='v2tbl'><thead><tr><th>tip</th><th>ayak</th>"
               "<th>n</th><th>söylenen</th><th>gerçek</th><th>fark</th>"
               "<th>z</th><th>birim getiri</th></tr></thead><tbody>")
        for x in sorted(sat, key=lambda z: -z["n"]):
            zc = "ng" if abs(x["z"]) >= 2 else ""
            gov += ("<tr><td>" + str(x["tip"]) + "</td><td>"
                    + str(x["ayak"]) + "</td><td>" + str(x["n"])
                    + ("" if x["yeterli"] else
                       " <span style='opacity:.5;'>(az)</span>")
                    + "</td><td>" + _pc(x["soylenen"]) + "</td><td>"
                    + _pc(x["gercek"]) + "</td><td>"
                    + f"{x['fark']*100:+.1f}".replace(".", ",") + "p"
                    + "</td><td class='" + zc + "'>"
                    + f"{x['z']:+.2f}".replace(".", ",") + "</td><td class='"
                    + ("ps" if x["getiri"] >= 0 else "ng") + "'>"
                    + _ipc(x["getiri"]) + "</td></tr>")
        gov += "</tbody></table>"
        st.markdown(
            "<div class='v2card'><div class='v2head'><h2>Kalibrasyon</h2>"
            "<div class='hint'>söylenen şans → gerçekleşen isabet</div>"
            "</div><div class='v2body'>" + gov +
            "<div class='sb' style='margin-top:var(--s3);'>Ağırlıklı "
            "ortalama: <b>söylenen " + _pc(soy) + " → gerçek " + _pc(ger)
            + "</b>.<br>Bu tablo kârı değil <b>dürüstlüğü</b> ölçer: "
            "kupon kaybetse de söylenen şans tutuyorsa sayı doğrudur. "
            "|z| ≥ 2 olan satır, farkın şansla açıklanamadığı yerdir. "
            "Yalnız güncel formül sürümüyle üretilmiş kuponlar sayılır — "
            "eski formülün tahminini bugünün sonuçlarıyla karşılaştırmak "
            "formül değişikliğini kalibrasyon bozukluğu diye raporlardı."
            + (f" Eski sürümde {kal['eski_surum']} kupon var, dışarıda."
               if kal.get("eski_surum") else "")
            + "</div></div></div>", unsafe_allow_html=True)

    # ── 5 · YOĞUNLAŞMA
    gov = ("<table class='v2tbl'><thead><tr><th>maç</th><th>pazar</th>"
           "<th>oran</th><th>sonuç</th><th>kaç kuponda</th></tr></thead>"
           "<tbody>")
    for x in yog:
        d = {"won": "kazandı", "lost": "kaybetti"}.get(x["durum"], "açık")
        ks = ("ps" if x["durum"] == "won"
              else ("ng" if x["durum"] == "lost" else ""))
        gov += ("<tr><td>" + str(x["ev"])[:20] + " – " + str(x["dep"])[:20]
                + "</td><td>" + str(x["market"]) + "</td><td>"
                + _sy(x["oran"]) + "</td><td class='" + ks + "'>" + d
                + "</td><td><b>" + str(x["kupon"]) + "</b></td></tr>")
    gov += "</tbody></table>"
    tepe = max((x["kupon"] for x in yog), default=0)
    st.markdown(
        "<div class='v2card'><div class='v2head'><h2>Yoğunlaşma</h2>"
        "<div class='hint'>tek bahis kaç kuponda</div></div>"
        "<div class='v2body'>" + gov +
        "<div class='sb' style='margin-top:var(--s3);'>En çok tekrarlanan "
        "bahis <b>" + str(tepe) + " kuponda</b>. O kuponlar bağımsız "
        "değildir: maç kaybedince hepsi birden gider. Kupon sayısı "
        "çeşitlilik sanılır, oysa risk tek maçta toplanmıştır."
        "</div></div></div>", unsafe_allow_html=True)
