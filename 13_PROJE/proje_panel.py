"""
PROJE 2027 — panel sayfaları
==============================
Excel'in altı sayfası, ama ELLE GİRİŞ YOK: p, yield ve kupon defteri
canlı veriden gelir. Plan bir temenni değil, ölçüm aleti olsun diye.

Her sayfa `sayfa_basligi` yardımcısını parametre olarak alır (app_v2'nin
_toto_sayfa kalıbı).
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


def _tl(v) -> str:
    return "{:,.0f}".format(float(v or 0)).replace(",", ".") + " ₺"


def _pc(v, b: int = 1) -> str:
    return f"{float(v or 0)*100:.{b}f}".replace(".", ",") + "%"


def _olcum():
    """Defterden ölçülen p ve yield — iki kaynaktan.

    oynanan : gerçekten oynanmış kuponlar (muhasebe)
    tum     : bütün sonuçlanmış kuponlar (kalibrasyon ve geniş örneklem)
    """
    try:
        import db
        import ferhan_kupon as FK
        import finans
        c = db.connect()
        try:
            d = finans.durum(c)
            para = FK.para_karnesi(c)
            r = c.execute(
                "SELECT durum, oran FROM ferhan_kupon "
                "WHERE durum IN ('kazandi','kaybetti')").fetchall()
        finally:
            c.close()
        n = len(r)
        kaz = sum(1 for x in r if x[0] == "kazandi")
        br = [(float(o) - 1 if s == "kazandi" else -1.0) for s, o in r]
        return {"ok": True, "finans": d, "para": para,
                "tum_n": n, "tum_p": (kaz / n) if n else 0.0,
                "tum_yield": (sum(br) / n) if n else 0.0}
    except Exception as e:
        return {"ok": False, "hata": f"{type(e).__name__}: {e}"}


# ──────────────────────────────────────────────────────────────────
def parametreler(sayfa_basligi):
    o = _olcum()
    kpi = [{"ad": "PLAN p", "deger": _pc(PV.PLAN_P, 0)},
           {"ad": "PLAN yield", "deger": _pc(PV.PLAN_YIELD, 0)}]
    if o["ok"] and o["tum_n"]:
        kpi += [{"ad": "ÖLÇÜLEN p", "deger": _pc(o["tum_p"]),
                 "cls": "ps" if o["tum_p"] >= PV.PLAN_P else "ng"},
                {"ad": "ÖLÇÜLEN yield", "deger": _pc(o["tum_yield"]),
                 "cls": "ps" if o["tum_yield"] > 0 else "ng"},
                {"ad": "Kupon", "deger": str(o["tum_n"])}]
    sayfa_basligi("Parametreler",
                  "Planın varsayımları ve defterden ÖLÇÜLEN karşılıkları.",
                  kpi)
    if o["ok"] and o["tum_n"]:
        fark = o["tum_p"] - PV.PLAN_P
        st.markdown(
            "<div class='v2card'><div class='v2body'><div class='dq'>"
            "<b>Planın motor parametresi ölçümle çelişiyor.</b> Plan "
            f"p={_pc(PV.PLAN_P, 0)} · yield {_pc(PV.PLAN_YIELD, 0)} "
            f"varsayıyor; defterde {o['tum_n']} sonuçlanmış kuponda "
            f"p={_pc(o['tum_p'])} · yield {_pc(o['tum_yield'])} ölçüldü. "
            f"Fark <b>{abs(fark)*100:.0f} puan</b>.<br>"
            "Bu sayfa farkı saklamaz: plan sütunu sabit kalır, ölçüm "
            "sütunu defterden gelir. p gerçekten yükselirse tablo "
            "kendiliğinden yeşile döner.</div></div></div>",
            unsafe_allow_html=True)
    gov = ("<table class='v2tbl'><thead><tr><th>parametre</th>"
           "<th>plan</th><th>açıklama</th></tr></thead><tbody>")
    for ad, deger, acik in PV.PARAMETRE_ACIKLAMA:
        v = (_pc(deger) if isinstance(deger, float) and deger <= 1
             else f"{deger:g}".replace(".", ","))
        gov += (f"<tr><td>{ad}</td><td><b>{v}</b></td>"
                f"<td style='opacity:.75;'>{acik}</td></tr>")
    gov += "</tbody></table>"
    st.markdown("<div class='v2card'><div class='v2head'><h2>Plan "
                "parametreleri</h2><div class='hint'>Excel · Parametreler"
                "</div></div><div class='v2body'>" + gov + "</div></div>",
                unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────
def aylik_plan(sayfa_basligi):
    o = _olcum()
    ol_y = o["tum_yield"] if (o["ok"] and o["tum_n"]) else 0.0
    sayfa_basligi("Plan",
                  "Önce kanıt, sonra para — plan ölçüme oturtuldu.",
                  [{"ad": "Plan p (ölçülen)", "deger": _pc(PV.PLAN_P)},
                   {"ad": "Plan oran", "deger": f"{PV.PLAN_ORAN:.2f}"},
                   {"ad": "Plan yield", "deger": _pc(PV.PLAN_YIELD, 2)},
                   {"ad": "Ölçülen yield", "deger": _pc(ol_y),
                    "cls": "ps" if ol_y > 0 else "ng"},
                   {"ad": "Risk tavanı",
                    "deger": f"{PV.RISK_TAVANI:.2f}"}])
    st.markdown(
        "<div class='v2card'><div class='v2body'><div class='dq'>"
        "<b>Plan 28.11.2026'da ölçüme oturtuldu.</b> İlk plan "
        f"p={_pc(PV.ILK_PLAN_P, 0)} · oran {PV.ILK_PLAN_ORAN:.2f} · yield "
        f"{_pc(PV.ILK_PLAN_YIELD, 0)} varsayıyordu. " + PV.ILK_PLAN_NOT +
        "<br>Yeni plan ölçülen <b>az riskli</b> sınıfa dayanıyor: "
        f"p={_pc(PV.PLAN_P)} · oran {PV.PLAN_ORAN:.2f} · yield "
        f"{_pc(PV.PLAN_YIELD, 2)} "
        f"(%95 aralığı {_pc(PV.YIELD_ALT, 1)}…{_pc(PV.YIELD_UST, 1)}).<br>"
        "<b>Bu bir kâr vaadi değil.</b> Az riskli sınıf da eksi; yalnızca "
        "başabaştan ayırt edilemeyecek kadar yakın. Bu yüzden plandaki "
        "para hedefleri <b>sıfır</b>: önce ileri ölçümde artı bir kenar "
        "gösterilecek, para hedefi ondan sonra TÜRETİLECEK."
        "</div></div></div>", unsafe_allow_html=True)
    plan = PV.aylik_hesap(PV.PLAN_YIELD)
    gercek = PV.aylik_hesap(ol_y)
    gov = ("<table class='v2tbl'><thead><tr><th>ay</th><th>faz</th>"
           "<th>kupon/ay</th><th>para hedefi</th><th>amaç</th>"
           "</tr></thead><tbody>")
    for p in plan:
        ph = (_tl(p["hedef"]) if p["hedef"]
              else "<span style='opacity:.6;'>kanıt bekliyor</span>")
        gov += (f"<tr><td><b>{p['ay']}</b></td><td style='opacity:.7;'>"
                f"{p['faz']}</td><td>{p['kupon']}</td><td>{ph}</td>"
                f"<td style='text-align:left;opacity:.8;'>{p['amac']}</td>"
                f"</tr>")
    gov += "</tbody></table>"
    # ── 5.000 ₺ İLE BAŞLARSAK NEREYE GİDER — ÜÇ YOL
    # ⚠️ Tek sayı verilmiyor, bilerek: ölçülen yield −%0,54 ve %95
    # aralığı −%6,0…+%4,9. Ortayı kesinlik gibi sunmak yanıltır.
    yol = PV.para_plani()
    pg = ("<table class='v2tbl'><thead><tr><th>ay</th>"
          "<th>KÖTÜ (−%6,0)</th><th>MERKEZ (−%0,5)</th>"
          "<th>İYİ (+%4,9)</th><th>± dalgalanma</th></tr></thead><tbody>")
    for x in yol:
        pg += (f"<tr><td><b>{x['ay']}</b></td>"
               f"<td class='ng'>{_tl(x['kotu'])}</td>"
               f"<td>{_tl(x['merkez'])}</td>"
               f"<td class='ps'>{_tl(x['iyi'])}</td>"
               f"<td style='opacity:.7;'>± {_tl(x['dalga'])}</td></tr>")
    pg += "</tbody></table>"
    st.markdown(
        "<div class='v2card'><div class='v2head'><h2>"
        + _tl(PV.BASLANGIC_SERMAYE) + " ile başlarsak nereye gider?</h2>"
        "<div class='hint'>pay " + _tl(PV.STAKE) + " · "
        + str(PV.KUPON_AY) + " kupon/ay</div></div><div class='v2body'>"
        + pg + "<div class='dq' style='margin-top:var(--s3);'>"
        "<b>Üç yol var çünkü tek sayı yalan olurdu.</b> Ölçülen yield "
        + _pc(PV.PLAN_YIELD, 2) + ", %95 aralığı " + _pc(PV.YIELD_ALT, 1)
        + "…" + _pc(PV.YIELD_UST, 1) + ". Ortayı kesinlik gibi sunmak, "
        "ilk planın hatasının tekrarı olurdu.<br>"
        "<b>Pay neden " + _tl(PV.STAKE) + "?</b> Kötü senaryoyu yıl "
        "sonuna taşıyan en büyük pay 55 ₺. 75 ₺'de kasa yıl bitmeden "
        "biter. Pay iyimsere göre değil, <b>kötüye göre</b> seçildi.<br>"
        "<b>± dalgalanma</b> ortalamanın etrafındaki savrulma: tek "
        "kuponun standart sapması 0,54, biriken sapma aylarla büyür. "
        "Gerçek yol bu üç çizginin arasında değil, etrafında gezinir."
        "</div></div></div>", unsafe_allow_html=True)
    st.markdown("<div class='v2card'><div class='v2body'>" + gov +
                "<div class='sb' style='margin-top:var(--s3);'>"
                "<b>Para hedefi kanıt gelene kadar sıfır.</b> Eksi "
                "yield'de hedef yazmak, matematiksel olarak "
                "tutturulamayacak bir sayıyı plana koymaktır — ilk planın "
                "hatası tam buydu.<br>Kanıt geldiğinde stake şu formülle "
                "TÜRETİLİR: hedef ÷ (kupon × ölçülen yield) × güvenlik "
                f"payı ({PV.GUVENLIK_PAYI}); bankroll = stake × "
                f"{PV.BANKROLL_KATSAYI}.</div></div></div>",
                unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────
def nakit_akisi(sayfa_basligi):
    o = _olcum()
    para = o.get("para") or {}
    kar = float(para.get("kar") or 0)
    sayfa_basligi("Nakit Akışı",
                  "Cep ↔ bankroll. Yalnız OYNANMIŞ kuponlardan.",
                  [{"ad": "Yatan (ciro)", "deger": _tl(para.get("yatan"))},
                   {"ad": "Kâr", "deger": _tl(kar),
                    "cls": "ps" if kar >= 0 else "ng"},
                   {"ad": "Vergi tahmini",
                    "deger": _tl(max(0.0, kar) * PV.VERGI_ORANI)},
                   {"ad": "Oynanan kupon",
                    "deger": str(para.get("oynanan", 0))}])
    st.markdown(
        "<div class='v2card'><div class='v2body'><div class='vd'>"
        "<b>İki kasa ayrı:</b> CEP (çekilen, vergi sonrası) ve BANKROLL "
        "(masada duran). Ay sonunda hedef kâr cebe çekilir, yalnız "
        "ertesi ayın bankroll'u masada kalır.<br>"
        f"<b>Ocak açılışı (plan):</b> {_tl(PV.BASLANGIC_SERMAYE)} merdiven "
        f"+ {_tl(PV.YEDEK_SERMAYE)} yedek = "
        f"{_tl(PV.BASLANGIC_SERMAYE + PV.YEDEK_SERMAYE)} cepten çıkar.<br>"
        "<b>Buradaki sayılar yalnız oynanmış kuponlardan gelir.</b> "
        "İşaretlenmemiş öneri para hesabına girmez — oynamadığın kuponun "
        "kârını cebe yazmak muhasebeyi hayale çevirir.</div></div></div>",
        unsafe_allow_html=True)
    if para.get("isaretsiz"):
        st.markdown(
            f"<div class='sb'>Defterde <b>{para['isaretsiz']}</b> "
            f"işaretsiz öneri var. Oynadıklarını Kupon Defteri sayfasından "
            f"işaretlemeden nakit akışı dolmaz.</div>",
            unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────
def gorevler(sayfa_basligi):
    sayfa_basligi("Görevler", "25 görev — faz faz, bitti sayılma kriteriyle.",
                  [{"ad": "Görev", "deger": str(len(PV.GOREVLER))}])
    gov = ("<table class='v2tbl'><thead><tr><th>ID</th><th>faz</th>"
           "<th>görev</th><th>bitti sayılma kriteri</th><th>sorumlu</th>"
           "</tr></thead><tbody>")
    for gid, faz, gorev, kriter, kim in PV.GOREVLER:
        gov += (f"<tr><td><b>{gid}</b></td><td style='opacity:.7;'>{faz}"
                f"</td><td>{gorev}</td><td style='opacity:.75;'>{kriter}"
                f"</td><td>{kim}</td></tr>")
    gov += "</tbody></table>"
    st.markdown("<div class='v2card'><div class='v2body'>" + gov +
                "</div></div>", unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────
def kupon_defteri(sayfa_basligi):
    """Defter + OYNANDI/ATLANDI işaretleme. Gerçek muhasebe burada."""
    try:
        import db
        import ferhan_kupon as FK
        c = db.connect()
        try:
            para = FK.para_karnesi(c)
            kuponlar = FK.son_kuponlar(c, 40)
        finally:
            c.close()
    except Exception as e:
        st.markdown(f"<div class='v2bos'>Defter okunamadı: "
                    f"{type(e).__name__}: {e}</div>", unsafe_allow_html=True)
        return
    import kupon_fisi as KF

    # ⚠️ ÜÇE AYRILIYOR (kullanıcı 15.11.2026: "kuponlardaki maçların saati
    # geçmiş"). İşaretsiz olmak karar bekliyor demek DEĞİL: maçı başlamış
    # kupon artık oynanamaz, onu karar listesine koymak kullanıcıyı
    # oynayamayacağı kupona bakmaya zorluyordu.
    # Ölçüldü: 43 işaretsiz açık kuponun 37'sinin en az bir ayağı
    # başlamıştı, 19'u tamamen geçmişti, yalnız 6'sı oynanabilirdi.
    esik = KF.simdi_iso()
    isaretsiz = [x for x in kuponlar if x.get("oynandi") is None]
    bekleyen = [x for x in isaretsiz if KF.oynanabilir(x, esik)]
    suresi_gecti = [x for x in isaretsiz if not KF.oynanabilir(x, esik)]
    gecmis = [x for x in kuponlar if x.get("oynandi") is not None]

    sayfa_basligi(
        "Kupon Defteri",
        "Öneri → oynandı/atlandı. İşaretlenmeyen kupon OYNANMAMIŞ sayılır.",
        [{"ad": "Oynanabilir", "deger": str(len(bekleyen)),
          "cls": "ps" if bekleyen else "ng"},
         {"ad": "Oynanan", "deger": str(para["oynanan"])},
         {"ad": "Atlanan", "deger": str(para["atlanan"])},
         {"ad": "Süresi geçmiş", "deger": str(len(suresi_gecti))},
         {"ad": "Kâr", "deger": _tl(para["kar"]),
          "cls": "ps" if para["kar"] >= 0 else "ng"}])
    st.markdown(KF.CSS, unsafe_allow_html=True)

    def _fisler(liste, karar: bool):
        for k in liste:
            kid = k["kupon_id"]
            st.markdown(KF.fis(k) + KF.olcu_seridi(k) + KF.journal(k),
                        unsafe_allow_html=True)
            if karar:
                a, b, _ = st.columns([1, 1, 2.4], gap="small")
                with a:
                    if st.button("Oynadım", key=f"oy_{kid}",
                                 use_container_width=True, type="primary"):
                        import db as _d
                        cc = _d.connect()
                        try:
                            FK.isaretle(kid, True, conn=cc)
                        finally:
                            cc.close()
                        st.rerun()
                with b:
                    if st.button("Atladım", key=f"at_{kid}",
                                 use_container_width=True):
                        import db as _d
                        cc = _d.connect()
                        try:
                            FK.isaretle(kid, False, sebep="elle atlandı",
                                        conn=cc)
                        finally:
                            cc.close()
                        st.rerun()
            else:
                oy = k.get("oynandi")
                gb = k.get("gercek_bahis")
                if oy is None:
                    # ⚠️ İŞARETSİZ ≠ ATLANDI. İkisini aynı yazmak, karar
                    # verilmemiş kuponu "atladım" diye kaydetmiş gibi
                    # gösterirdi; defterde o fark duruyor.
                    not_ = "işaretlenmedi · maçı başladığı için oynanamadı"
                elif oy == 1:
                    not_ = "oynandı" + (f" · {_tl(gb)}" if gb else "")
                else:
                    not_ = "atlandı" + (f" · {k.get('atlama_sebebi')}"
                                        if k.get("atlama_sebebi") else "")
                st.markdown(f"<div class='sb' style='margin:-2px 0 10px;'>"
                            f"{not_}</div>", unsafe_allow_html=True)

    if bekleyen:
        st.markdown("<h3 style='margin:var(--s4) 0 var(--s2);'>Oynanabilir "
                    "<span style='font-weight:400;opacity:.6;"
                    f"font-size:13px;'>· {len(bekleyen)} kupon · maçı "
                    "başlamamış</span></h3>", unsafe_allow_html=True)
        _fisler(bekleyen[:12], True)
    else:
        st.markdown(
            "<div class='v2bos'>Şu an oynanabilir kupon yok — "
            "işaretsiz kuponların hepsinin maçı başlamış. Saat başı "
            "üretici yeni maçlar geldikçe kupon kuracak.</div>",
            unsafe_allow_html=True)
    if suresi_gecti:
        st.markdown(
            "<h3 style='margin:var(--s5) 0 var(--s2);'>Süresi geçmiş "
            "<span style='font-weight:400;opacity:.6;font-size:13px;'>· "
            f"{len(suresi_gecti)} kupon · maçı başladı, oynanamaz</span>"
            "</h3>", unsafe_allow_html=True)
        st.markdown(
            "<div class='sb' style='margin-bottom:var(--s3);'>Bunlar "
            "işaretlenmedi, yani <b>oynanmamış</b> sayılıyorlar ve para "
            "hesabına girmiyorlar. Kalibrasyon karnesine ise giriyorlar: "
            "söylenen şansın tutup tutmadığı, kuponun oynanıp "
            "oynanmamasından bağımsızdır.</div>", unsafe_allow_html=True)
        with st.expander(f"{len(suresi_gecti)} süresi geçmiş kuponu göster"):
            _fisler(suresi_gecti[:8], False)
    if gecmis:
        st.markdown("<h3 style='margin:var(--s5) 0 var(--s2);'>İşaretlenmiş"
                    "</h3>", unsafe_allow_html=True)
        _fisler(gecmis[:10], False)

    # ══════════════════════════════════════════════════════════════
    # SONUÇLANANLAR · KUPON KARTI — "oynasaydık tutar mıydı"
    # ══════════════════════════════════════════════════════════════
    # Kullanıcı (06.12.2026): "Ben oynasam da oynamasam da bu kuponu
    # oynasaydık tutar mıydı tutmaz mıydı? ... Kuponları da ajanlardaki
    # karta benzer ama biraz daha detaylı tutacağız ... sonrasında niye
    # tutmadı gerekçesi de olmalı."
    #
    # ⚠️ KART AJAN KARTINDAN DAHA DETAYLI OLMAK ZORUNDA: ayak sonucu,
    # kuponu BİTİREN ayak ve her ayağın yanında o ajanın o pazardaki
    # ÖLÇÜLEN sicili. Model "bu ayak %90" diyor; sicil o ajanın aynı
    # pazarda gerçekte ne yaptığını söylüyor. Kartın değeri o farkta.
    st.markdown("<h3 style='margin:var(--s5) 0 var(--s2);'>Sonuçlananlar "
                "<span style='font-weight:400;opacity:.6;font-size:13px;'>"
                "· oynasaydık ne olurdu</span></h3>",
                unsafe_allow_html=True)
    st.markdown(
        "<div class='sb' style='margin-bottom:var(--s3);'>Buradaki sayılar "
        "<b>hipotez</b>: kupon oynanmış olsun ya da olmasın, standart "
        "100 ₺ ile oynanmış sayılıp sonucu hesaplanıyor. Ajanlarda maç "
        "bazında tuttuğumuz kaydın kupon karşılığı bu. Gerçek para yalnız "
        "“oynandı” işaretli kuponlarda geçerli ve kartın altında ayrıca "
        "yazıyor.</div>", unsafe_allow_html=True)
    try:
        import db as _d3
        _c3 = _d3.connect()
        try:
            _sonuclu = _c3.execute(
                "SELECT kupon_id FROM ferhan_kupon "
                "WHERE durum IN ('kazandi','kaybetti') "
                "ORDER BY sonuc_ts DESC, uretim_ts DESC LIMIT 8").fetchall()
            # Sicil BİR KEZ hesaplanır, her karta aynı sözlük verilir:
            # kart başına yeniden sorgulamak aynı taramayı 8 kez yapardı.
            _sicil = FK._ayak_sicili(_c3)
            _kartlar = [FK.kupon_karti(r[0], conn=_c3, sicil=_sicil)
                        for r in _sonuclu]
        finally:
            _c3.close()
    except Exception as _e3:
        _kartlar = []
        st.markdown(f"<div class='v2bos'>Kartlar okunamadı: "
                    f"{type(_e3).__name__}: {_e3}</div>",
                    unsafe_allow_html=True)
    if _kartlar:
        for _kk in _kartlar:
            st.markdown(KF.kart(_kk), unsafe_allow_html=True)
    elif not _kartlar:
        st.markdown("<div class='v2bos'>Henüz sonuçlanmış kupon yok.</div>",
                    unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────
def kurallar(sayfa_basligi):
    o = _olcum()
    ks = (o.get("finans") or {}).get("kill_switch") or {}
    d = ks.get("durum", "—")
    sayfa_basligi("Kurallar ve Limitler",
                  "Para kuralları, kill-switch ve dış limitler.",
                  [{"ad": "KILL-SWITCH", "deger": d,
                    "cls": "ng" if d in ("DUR", "YAVAŞLA") else "ps"},
                   {"ad": "son 20 p",
                    "deger": _pc(ks["p20"]) if ks.get("p20") is not None
                    else "—"},
                   {"ad": "son 40 p",
                    "deger": _pc(ks["p40"]) if ks.get("p40") is not None
                    else "—"}])
    if ks.get("sebep"):
        st.markdown(f"<div class='dq'><b>{d}</b> — {ks['sebep']}</div>",
                    unsafe_allow_html=True)
    grup = {}
    for tur, metin in PV.KURALLAR:
        grup.setdefault(tur, []).append(metin)
    for tur, L in grup.items():
        gov = "".join(f"<li style='margin:4px 0;'>{x}</li>" for x in L)
        st.markdown(f"<div class='v2card'><div class='v2head'><h2>{tur}</h2>"
                    f"</div><div class='v2body'><ul style='margin:0;"
                    f"padding-left:18px;'>{gov}</ul></div></div>",
                    unsafe_allow_html=True)
