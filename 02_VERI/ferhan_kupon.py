"""
KUPONLAR FERHAN — üretilen kuponu SAKLA, sonucu izle, iddiayı DENETLE
======================================================================
kupon_orkestra.py "bu kuponun kazanma şansı %60" diyor. Bu modül o cümleyi
denetlenebilir yapar: kuponu üretildiği an yazar, sonucu gelince kapatır ve
SÖYLENEN şans ile GERÇEKLEŞEN isabeti karşılaştırır.

⚠️ NEDEN ŞART: saklanmayan iddia hiçbir zaman yanlış çıkmaz. Bu projede
ölçülmeyen her şey sessizce bozuldu (bkz. Mavi Takım, lig kodu, canlı
pencere). Kuponun şansını ekrana yazıp kaydetmemek, kendi kendini
denetlemeyen bir vaat olurdu.

SONUÇ NEREDEN GELİYOR — YENİDEN HESAPLANMAZ
--------------------------------------------
Kuponun ayakları uydurma değil; ajanların `paper_bets`'teki GERÇEK açık
pozisyonları. O yüzden ayağın sonucu `paper_bets.status`'tan okunur.
Pazar mantığı (1X2 · KG · ALT/ÜST · kombo · gol bandı) burada İKİNCİ KEZ
yazılmaz — yazılsa iki kopya kaçınılmaz olarak birbirinden ayrışır ve
hangisinin doğru olduğu bilinemez. Tek kaynak paper_engine.

Kupon durumu: ayakların hepsi won → kazandı · biri lost → kaybetti ·
hepsi void → iptal · kalanı → hâlâ açık (karneye GİRMEZ).

KARNE = KALİBRASYON SINAVI
---------------------------
Asıl çıktı kâr değil, şu: "%60 dediklerimin %60'ı tuttu mu?" Tutmuyorsa
olasılık yanlıştır ve kuponun ödemesi ne olursa olsun sayı anlamsızdır.
Bu yüzden karne hem SÖYLENEN ortalama şansı hem GERÇEKLEŞEN isabeti,
hem de aralarındaki farkın z'sini verir (Poisson-binom standart hatası —
her kuponun kendi olasılığı farklı olduğu için düz binom yanlış olurdu).
"""
from __future__ import annotations

import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import db  # noqa: E402

# Karne için asgari kupon sayısı: altında kalibrasyon farkı gürültüdür.
ASGARI_KUPON = 20

# Ayak sicili için asgari ayak sayısı. kasa.ASGARI_N ile aynı eşik:
# altında "bu ajan bu pazarda iyi/kötü" demek kanıt değil izlenim olur.
ASGARI_AYAK = 30

# STANDART BAHİS — her kupon 100 TL oynanmış gibi kaydedilir (kullanıcı
# kararı, 01.11.2026). Sabit olması şart: değişken bahisle kuponların
# getirisi karşılaştırılamaz, iyi kupon mu büyük bahis mi anlaşılmaz.
# Ajanların defteriyle aynı form: bahis · potansiyel · dönen · kâr.
BAHIS = 100.0


def _surum() -> int:
    """Tahmini üreten formülün sürümü (kupon_orkestra.FORMUL_SURUM)."""
    try:
        import kupon_orkestra
        return int(kupon_orkestra.FORMUL_SURUM)
    except Exception:
        return 0


def _ts() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def kupon_kimligi(tip: str, ayaklar: list[dict], surum: int | None = None) -> str:
    """Kuponun KİMLİĞİ = seçimlerinin kümesi + FORMÜL SÜRÜMÜ (oranı değil).

    Saat başı yeniden üretilince aynı kupon yeni satır açmaz; yoksa aynı
    kupon günde 12 kez sayılır ve kalibrasyon karnesi şişer.

    Sürüm kimliğe DAHİL: formül değişince aynı seçimler yeni bir tahmindir
    ve yeni satır açmalıdır. Dahil olmasaydı, düzeltilmiş olasılık
    "zaten var" diye sessizce atlanır, defterde yalnız eski yanlış değer
    kalırdı.
    """
    s = _surum() if surum is None else surum
    parca = sorted("{}|{}|{}".format(a.get("mac_id"), a.get("market"),
                                     a.get("pick")) for a in ayaklar)
    ham = f"{tip}::v{s}::" + "++".join(parca)
    return hashlib.sha1(ham.encode("utf-8")).hexdigest()[:16]


# ----------------------------------------------------------------------
# TABLO
# ----------------------------------------------------------------------
def kur(conn=None) -> None:
    kapat = conn is None
    conn = conn or db.connect()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ferhan_kupon (
                kupon_id     TEXT PRIMARY KEY,
                uretim_ts    TEXT,
                tip          TEXT,
                ayak         INTEGER,
                oran         REAL,
                sans         REAL,
                fiyat_sansi  REAL,
                bek_getiri   REAL,
                durum        TEXT,
                sonuc_ts     TEXT,
                surum        INTEGER,
                -- Ajanların paper_coupons formuyla birebir aynı alanlar:
                -- stake · potential_return · actual_return · pnl · reasoning
                bahis        REAL,
                potansiyel   REAL,
                donen        REAL,
                kar          REAL,
                gerekce      TEXT,
                -- ── OYNANDI / ATLANDI (kullanıcı kararı 15.11.2026) ──
                -- NULL = işaretlenmedi = OYNANMADI. Kullanıcı şartı:
                -- "oynandı/oynanmadı (eğer işaretli değilse) gibi kolay
                -- şekilde yapılabilmeli, kayıtlar gerçek muhasebe olmalı."
                -- Para hesabı YALNIZ oynandi=1 satırlardan çıkar.
                oynandi      INTEGER,
                gercek_bahis REAL,
                atlama_sebebi TEXT,
                isaret_ts    TEXT
            )""")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ferhan_kupon_ayak (
                kupon_id  TEXT,
                sira      INTEGER,
                bet_id    TEXT,
                mac_id    TEXT,
                ajan      TEXT,
                ev        TEXT,
                dep       TEXT,
                market    TEXT,
                pick      TEXT,
                oran      REAL,
                p         REAL,
                kickoff   TEXT,
                -- paper_bets.reason / implied_prob / edge karşılıkları
                p_piyasa  REAL,
                kenar     REAL,
                kanit     INTEGER,
                gerekce   TEXT
            )""")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_fk_ayak_tekil "
                     "ON ferhan_kupon_ayak (kupon_id, sira)")
        conn.execute("CREATE INDEX IF NOT EXISTS ix_fk_durum "
                     "ON ferhan_kupon (durum, uretim_ts)")
        conn.commit()
        # ⚠️ ALTER'ler CREATE'ler COMMIT EDİLDİKTEN SONRA, tek tek.
        # İlk yazımda ALTER, CREATE ile commit ARASINDAYDI: PostgreSQL'de
        # DDL işlemseldir, ALTER "sütun zaten var" diye patlayıp rollback
        # çağrılınca tabloyu yaratan CREATE de geri alınıyordu. SQLite'ta
        # şansa çalıştı, üretimde ilk koşuda kırılırdı.
        for tablo, sutun, tip in (
                ("ferhan_kupon", "surum", "INTEGER"),
                ("ferhan_kupon", "bahis", "REAL"),
                ("ferhan_kupon", "potansiyel", "REAL"),
                ("ferhan_kupon", "donen", "REAL"),
                ("ferhan_kupon", "kar", "REAL"),
                ("ferhan_kupon", "gerekce", "TEXT"),
                ("ferhan_kupon", "oynandi", "INTEGER"),
                ("ferhan_kupon", "gercek_bahis", "REAL"),
                ("ferhan_kupon", "atlama_sebebi", "TEXT"),
                ("ferhan_kupon", "isaret_ts", "TEXT"),
                # ⚠️ OYUN SONRASI JOURNAL. Ajanların paper_bets.postmortem
                # alanının kupon karşılığı. Kullanıcı (28.11.2026):
                # "ajanlardaki gerekçeler gibi kupon gerekçeleri de olmalı,
                #  oynamadan önce VE oyundan sonra — journal mantığı".
                # Gerekçe NEDEN oynandığını, sonuç notu NE OLDUĞUNU yazar;
                # ikisi yan yana durmazsa ders çıkarılamaz.
                ("ferhan_kupon", "sonuc_notu", "TEXT"),
                # ⚠️ AYAK SONUCUNU DONDURAN SÜTUNLAR. Kullanıcı (06.12.2026):
                # "ajanlarda maç bazlı tuttuğumuzu kupon için yapacağız".
                # Ayağın tuttuğu/tutmadığı eskiden HER SORGUDA paper_bets'e
                # CAST'li JOIN ile canlı soruluyordu. İki sakıncası vardı:
                #  · kuponun tarihi kendi kaydında durmuyordu — paper_bets
                #    budanırsa/düzeltilirse geçmiş sessizce değişirdi;
                #  · CAST'li eşitlik indeksi kullanmıyor (bkz. denetimdeki
                #    aynı tuzak), her kupon için tam tarama demekti.
                # Artık sonuç KAPANIŞTA bir kez yazılır, sonra okunur.
                ("ferhan_kupon_ayak", "sonuc", "TEXT"),
                ("ferhan_kupon_ayak", "sonuc_ts", "TEXT"),
                ("ferhan_kupon_ayak", "p_piyasa", "REAL"),
                ("ferhan_kupon_ayak", "kenar", "REAL"),
                ("ferhan_kupon_ayak", "kanit", "INTEGER"),
                ("ferhan_kupon_ayak", "gerekce", "TEXT")):
            try:
                conn.execute(f"ALTER TABLE {tablo} ADD COLUMN {sutun} {tip}")
                conn.commit()
            except Exception:
                conn.rollback()     # sütun zaten var
    finally:
        if kapat:
            conn.close()



def _yz(v: float, b: int = 1) -> str:
    return f"{v*100:.{b}f}".replace(".", ",")


def _sy(v: float, b: int = 2) -> str:
    """Ondalık ayırıcı VİRGÜL — proje geneliyle aynı. Gerekçe metninde
    "2.33" ile "%28,9" yan yana durunca okuyan iki ayrı birim sanıyor."""
    return f"{v:.{b}f}".replace(".", ",")


def ayak_gerekcesi(a: dict) -> str:
    """Bu ayak neden burada ve olasılığı NEREDEN geliyor.

    Ajanların paper_bets.reason alanının karşılığı. Olasılığın kaynağını
    açıkça yazar: kanıt varsa ajanın ölçülmüş alt sınırı, yoksa piyasanın
    marjsız olasılığı. Kaynağı yazmayan bir sayı denetlenemez.
    """
    oran = float(a.get("oran") or 0)
    p = float(a.get("p") or 0)
    ajan = str(a.get("ajan") or "?")
    ima = float(a.get("ima") or 0)
    taban = str(a.get("taban") or "")
    # ⚠️ METİN HESABI ANLATMAK ZORUNDA. Burada bir süre "1/oran + kenar
    # alt sınırı" yazıyordu; oysa sayı çoktan ÖLÇÜLEN BANT oranından
    # geliyordu (1,14 için 1/1,14+0,043 = %92,0 olurdu, deftere yazılan
    # %79,3'tü — yani metin kendi sayısını açıklamıyordu). Yanlış
    # açıklama, yanlış sayıdan daha sinsi: sayı denetlenir, açıklamaya
    # inanılır.
    if taban == "olcum":
        tn = int(a.get("taban_n") or 0)
        fark = p - (1.0 / max(oran, 1e-9) / max(ima, 1.0))
        return (f"{ajan} · şans = AYNI FİYAT BANDINDA ölçülen gerçekleşme "
                f"oranı = %{_yz(p)} (n={tn}; fiyatın marjsız imâsından "
                f"{'+' if fark >= 0 else '−'}{_yz(abs(fark))}p). Bant oranı "
                f"marjı da ajanların toplu becerisini de içinde taşır; "
                f"üstüne kenar EKLENMEZ.")
    if taban == "fiyat":
        return (f"{ajan} · bandında ölçüm yok → şans = piyasanın MARJSIZ "
                f"olasılığı: 1/{_sy(oran)} ÷ {_sy(ima, 3)} = %{_yz(p)}")
    # taban bilgisi yok (eski kayıt ya da başka üretici)
    if a.get("kanit"):
        kenar = float(a.get("kenar") or 0)
        return (f"{ajan} · KANIT VAR → şans %{_yz(p)} "
                f"(marjsız fiyattan {_yz(kenar)}p fark)")
    return (f"{ajan} · kanıt yok → şans = piyasanın MARJSIZ olasılığı: "
            f"1/{_sy(oran)} ÷ {_sy(ima, 3)} = %{_yz(p)}")


def kupon_gerekcesi(k: dict, bahis: float = None) -> str:
    """Kuponun tamamının gerekçesi — paper_coupons.reasoning karşılığı."""
    b = BAHIS if bahis is None else bahis
    oran = float(k.get("oran") or 0)
    sans = float(k.get("sans") or 0)
    piy = float(k.get("fiyat_sansi") or 0)
    bg = float(k.get("bek_getiri") or 0)
    fark = sans - piy
    isaret = "+" if fark >= 0 else "−"
    sat = [f"{k.get('ayak')} ayak · ödeme {_sy(oran)} · şans %{_yz(sans)} "
           f"(marjsız piyasa %{_yz(piy)}, fark {isaret}{_yz(abs(fark))}p)",
           f"{b:.0f} TL oynanırsa: kazanırsa {b*oran:.0f} TL · "
           f"1 TL karşılığı {_sy(bg, 3)} TL"]
    if fark <= 0.0005:
        sat.append("Kenar YOK: şans tam olarak fiyatın marjsız dediği kadar. "
                   "Beklenen getiri 1 TL'nin altında, fark marjdır.")
    for a in (k.get("ayaklar") or []):
        sat.append("  · " + ayak_gerekcesi(a))
    return chr(10).join(sat)

# ----------------------------------------------------------------------
# KAYIT
# ----------------------------------------------------------------------
def kaydet(kuponlar: list[dict], tip: str = "normal", conn=None) -> int:
    """Üretilen kuponları defterine yaz. Aynı kupon ikinci kez yazılmaz."""
    if not kuponlar:
        return 0
    kapat = conn is None
    conn = conn or db.connect()
    yeni = 0
    surum = _surum()
    try:
        kur(conn)
        for k in kuponlar:
            ayaklar = k.get("ayaklar") or []
            if not ayaklar:
                continue
            kid = kupon_kimligi(tip, ayaklar)
            if conn.execute("SELECT 1 FROM ferhan_kupon WHERE kupon_id = ?",
                            (kid,)).fetchone():
                continue
            conn.execute(
                "INSERT INTO ferhan_kupon (kupon_id, uretim_ts, tip, ayak, "
                "oran, sans, fiyat_sansi, bek_getiri, durum, surum, "
                "bahis, potansiyel, gerekce) "
                "VALUES (?,?,?,?,?,?,?,?,'acik',?,?,?,?)",
                (kid, _ts(), tip, int(k["ayak"]), float(k["oran"]),
                 float(k["sans"]), float(k.get("fiyat_sansi") or 0),
                 float(k.get("bek_getiri") or 0), surum,
                 BAHIS, BAHIS * float(k["oran"]), kupon_gerekcesi(k)))
            for i, a in enumerate(ayaklar):
                conn.execute(
                    "INSERT INTO ferhan_kupon_ayak (kupon_id, sira, bet_id, "
                    "mac_id, ajan, ev, dep, market, pick, oran, p, kickoff, "
                    "p_piyasa, kenar, kanit, gerekce) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (kid, i, str(a.get("bet_id") or ""),
                     str(a.get("mac_id") or ""), str(a.get("ajan") or ""),
                     str(a.get("ev") or ""), str(a.get("dep") or ""),
                     str(a.get("market") or ""), str(a.get("pick") or ""),
                     float(a.get("oran") or 0), float(a.get("p") or 0),
                     str(a.get("kickoff") or ""),
                     float(a.get("p_piyasa") or 0), float(a.get("kenar") or 0),
                     1 if a.get("kanit") else 0, ayak_gerekcesi(a)))
            yeni += 1
        conn.commit()
    finally:
        if kapat:
            conn.close()
    return yeni


# ----------------------------------------------------------------------
# SONUÇLANDIRMA
# ----------------------------------------------------------------------
def _sonuc_notu(conn, kid: str, durum: str, oran, bahis, donen) -> str:
    """OYUN SONRASI JOURNAL — kuponu ne bitirdi?

    ⚠️ Ajanların postmortem'i gibi, ama kupon düzeyinde. Üç soruya
    cevap verir:
      · hangi ayak kaybettirdi (ve hangi ajandan geldi),
      · söylenen şans ne kadardı,
      · para ne oldu.
    Kaybeden ayağı ADIYLA yazmak şart: "kupon tuttu/tutmadı" bilgi
    taşımaz; aynı ajanın aynı pazarda tekrar tekrar kaybettiğini ancak
    bu not gösterir.
    """
    try:
        r = conn.execute(
            "SELECT a.ev, a.dep, a.market, a.pick, a.oran, a.ajan, "
            "       COALESCE(b.status,'open') "
            "FROM ferhan_kupon_ayak a "
            "LEFT JOIN paper_bets b ON CAST(b.bet_id AS TEXT) = a.bet_id "
            "WHERE a.kupon_id = ? ORDER BY a.sira", (kid,)).fetchall()
        k = conn.execute("SELECT sans, tip FROM ferhan_kupon "
                         "WHERE kupon_id = ?", (kid,)).fetchone()
        sans = float((k[0] if k else 0) or 0)
        tip = str((k[1] if k else "") or "")
    except Exception:
        return ""
    kaybeden, kazanan = [], []
    for ev, dep, mkt, pick, o, ajan, st in r:
        ad = (f"{str(ev or '')[:16]}–{str(dep or '')[:14]} "
              f"{mkt}/{pick} @{float(o or 0):.2f} "
              f"[{str(ajan or '?').rsplit('_', 1)[0]}]")
        (kaybeden if st == "lost" else kazanan).append(ad)
    sat = [f"SONUÇ: {durum.upper()} · {tip} · oran "
           f"{float(oran or 0):.2f} · söylenen şans %{sans*100:.1f}"]
    kar = float(donen or 0) - float(bahis or 0)
    sat.append(f"para: bahis {float(bahis or 0):.0f} → dönen "
               f"{float(donen or 0):.0f} (kâr {kar:+.0f})")
    if kaybeden:
        sat.append(f"kaybettiren ayak ({len(kaybeden)}/{len(r)}):")
        sat += [f"  ✗ {x}" for x in kaybeden]
    if kazanan and durum != "kazandi":
        sat.append(f"tutan ayaklar ({len(kazanan)}):")
        sat += [f"  ✓ {x}" for x in kazanan[:6]]
    elif durum == "kazandi":
        sat.append(f"tüm {len(kazanan)} ayak tuttu")
    return chr(10).join(sat)


def sonuclandir(conn=None) -> dict:
    """Açık kuponları ayaklarının paper_bets durumundan kapat.

    ⚠️ Pazar mantığı burada YOK — bilerek. Ayak zaten bir paper_bets
    satırıdır ve onu paper_engine sonuçlandırır. İkinci bir hesap, iki
    doğru cevap üretir ve hangisinin geçerli olduğu bilinemez.
    """
    kapat = conn is None
    conn = conn or db.connect()
    try:
        kur(conn)
        acik = conn.execute(
            "SELECT kupon_id, oran, COALESCE(bahis,?) FROM ferhan_kupon "
            "WHERE durum = 'acik'", (BAHIS,)).fetchall()
        sayac = {"kazandi": 0, "kaybetti": 0, "iptal": 0, "acik": 0}
        for kid, oran, bahis in acik:
            ayak = conn.execute(
                "SELECT a.sira, b.status FROM ferhan_kupon_ayak a "
                "LEFT JOIN paper_bets b ON CAST(b.bet_id AS TEXT) = a.bet_id "
                "WHERE a.kupon_id = ?", (kid,)).fetchall()
            if not ayak:
                continue
            durumlar = [(d or "open") for _, d in ayak]
            if any(d == "lost" for d in durumlar):
                yeni = "kaybetti"
            elif all(d == "won" for d in durumlar):
                yeni = "kazandi"
            elif all(d == "void" for d in durumlar):
                yeni = "iptal"
            else:
                # Hâlâ bekleyen ayak var. Bitmemiş kupon karneye GİRMEZ;
                # yarısı tutmuş kuponu "kazandı" saymak en bariz şişirme yolu.
                sayac["acik"] += 1
                continue
            # Ajanların formu: dönen (actual_return) ve kâr (pnl).
            # İPTAL'de bahis geri döner, kâr sıfırdır — kaybetmiş saymak
            # getiriyi olduğundan kötü gösterirdi.
            b = float(bahis or BAHIS)
            if yeni == "kazandi":
                donen = b * float(oran or 0)
            elif yeni == "iptal":
                donen = b
            else:
                donen = 0.0
            not_ = _sonuc_notu(conn, kid, yeni, oran, b, donen)
            simdi = _ts()
            # Ayak sonucunu DONDUR: kupon kapandığı anda her ayağın ne
            # olduğu kuponun kendi satırına yazılır. Bundan sonra kartlar
            # ve ölçüm bu dondurulmuş değeri okur, paper_bets'e sormaz.
            for sira, d in ayak:
                conn.execute("UPDATE ferhan_kupon_ayak SET sonuc = ?, "
                             "sonuc_ts = ? WHERE kupon_id = ? AND sira = ?",
                             ((d or "open"), simdi, kid, sira))
            conn.execute("UPDATE ferhan_kupon SET durum = ?, sonuc_ts = ?, "
                         "donen = ?, kar = ?, sonuc_notu = ? "
                         "WHERE kupon_id = ?",
                         (yeni, simdi, donen, donen - b, not_, kid))
            sayac[yeni] += 1
        conn.commit()
        return sayac
    finally:
        if kapat:
            conn.close()


# ----------------------------------------------------------------------
# KARNE — SÖYLENEN ŞANS vs GERÇEKLEŞEN İSABET
# ----------------------------------------------------------------------
def karne(conn=None) -> dict:
    """Şekil başına kalibrasyon sınavı + gerçekleşen birim getiri."""
    kapat = conn is None
    conn = conn or db.connect()
    try:
        kur(conn)
        # ⚠️ YALNIZ GÜNCEL FORMÜL. Başka bir formülle üretilmiş tahmini
        # bugünün gerçekleşmeleriyle karşılaştırmak, formül değişikliğini
        # kalibrasyon bozukluğu diye raporlar.
        sr = _surum()
        r = conn.execute(
            "SELECT tip, ayak, oran, sans, durum, COALESCE(bahis,?), "
            "       COALESCE(kar,0) FROM ferhan_kupon "
            "WHERE durum IN ('kazandi','kaybetti') "
            "AND COALESCE(surum,0) = ?", (BAHIS, sr)).fetchall()
        acik = conn.execute("SELECT COUNT(*) FROM ferhan_kupon "
                            "WHERE durum = 'acik' AND COALESCE(surum,0) = ?",
                            (sr,)).fetchone()[0]
        eski = conn.execute("SELECT COUNT(*) FROM ferhan_kupon "
                            "WHERE COALESCE(surum,0) <> ?", (sr,)).fetchone()[0]
    finally:
        if kapat:
            conn.close()
    from collections import defaultdict
    g = defaultdict(list)
    for tip, ayak, oran, sans, durum, bahis, kar in r:
        g[(tip, int(ayak))].append((float(oran), float(sans),
                                    1 if durum == "kazandi" else 0,
                                    float(bahis or 0), float(kar or 0)))
    out = []
    for (tip, ayak), K in sorted(g.items()):
        n = len(K)
        soylenen = sum(x[1] for x in K) / n
        gercek = sum(x[2] for x in K) / n
        # Poisson-binom: her kuponun kendi p'si var, düz binom SE'si yanlış.
        var = sum(x[1] * (1 - x[1]) for x in K)
        se = (var ** 0.5) / n if var > 0 else 0.0
        getiri = sum((x[0] - 1.0) if x[2] else -1.0 for x in K) / n
        yatan = sum(x[3] for x in K)
        kar = sum(x[4] for x in K)
        out.append({"tip": tip, "ayak": ayak, "n": n,
                    "soylenen": soylenen, "gercek": gercek,
                    "fark": gercek - soylenen,
                    "z": (gercek - soylenen) / se if se else 0.0,
                    "getiri": getiri, "yeterli": n >= ASGARI_KUPON,
                    "yatan": yatan, "kar": kar,
                    "roi": (kar / yatan) if yatan else 0.0})
    return {"satirlar": out, "acik": int(acik), "surum": sr,
            "toplam_yatan": sum(x["yatan"] for x in out),
            "toplam_kar": sum(x["kar"] for x in out),
            "eski_surum": int(eski),
            "sonuclanan": sum(x["n"] for x in out)}


def isaretle(kupon_id: str, oynandi: bool, bahis: float = None,
             sebep: str = "", conn=None) -> bool:
    """Kuponu OYNANDI ya da ATLANDI diye işaretle.

    ⚠️ İŞARETLENMEYEN KUPON OYNANMAMIŞ SAYILIR. Varsayılanın "oynandı"
    olması, unutulan her kuponu cebe yazardı — muhasebe o anda hayal
    olur. Bu yüzden NULL = oynanmadı.

    `bahis` verilmezse plandaki bahis kullanılır; verilirse GERÇEK tutar
    yazılır ve plandan sapma görünür kalır.
    """
    kapat = conn is None
    conn = conn or db.connect()
    try:
        kur(conn)
        r = conn.execute("SELECT bahis FROM ferhan_kupon WHERE kupon_id = ?",
                         (kupon_id,)).fetchone()
        if not r:
            return False
        plan = float(r[0] or BAHIS)
        conn.execute(
            "UPDATE ferhan_kupon SET oynandi = ?, gercek_bahis = ?, "
            "atlama_sebebi = ?, isaret_ts = ? WHERE kupon_id = ?",
            (1 if oynandi else 0,
             (float(bahis) if bahis is not None else plan) if oynandi else 0.0,
             "" if oynandi else str(sebep or "")[:200], _ts(), kupon_id))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        if kapat:
            conn.close()


def para_karnesi(conn=None) -> dict:
    """GERÇEK MUHASEBE — yalnız OYNANAN kuponlardan.

    ⚠️ karne() ile karıştırılmamalı. İkisi FARKLI soruları cevaplar:
        karne()        "şans %60 dedim, %60'ı tuttu mu?" → kalibrasyon,
                       oynansın oynanmasın BÜTÜN sonuçlanmış kuponlar
        para_karnesi() "ne kazandım?" → yalnız oynananlar
    Oynamadığın kuponun kârını cebe yazmak, bu ayrımı kaybetmekle olur.
    """
    kapat = conn is None
    conn = conn or db.connect()
    try:
        kur(conn)
        r = conn.execute(
            "SELECT durum, COALESCE(gercek_bahis, bahis, ?), oran, "
            "       COALESCE(kar, 0) FROM ferhan_kupon "
            "WHERE oynandi = 1", (BAHIS,)).fetchall()
        oneri = conn.execute(
            "SELECT COUNT(*) FROM ferhan_kupon").fetchone()[0]
        atlanan = conn.execute(
            "SELECT COUNT(*) FROM ferhan_kupon WHERE oynandi = 0"
        ).fetchone()[0]
        isaretsiz = conn.execute(
            "SELECT COUNT(*) FROM ferhan_kupon WHERE oynandi IS NULL"
        ).fetchone()[0]
    finally:
        if kapat:
            conn.close()
    kapanan = [x for x in r if x[0] in ("kazandi", "kaybetti")]
    yatan = sum(float(x[1] or 0) for x in kapanan)
    # Kâr sütunu PLAN bahsiyle yazılmış olabilir; gerçek bahisle ölçekle.
    kar = 0.0
    for durum, bahis, oran, _k in kapanan:
        b = float(bahis or 0)
        kar += (b * float(oran or 0) - b) if durum == "kazandi" else -b
    kazanan = sum(1 for x in kapanan if x[0] == "kazandi")
    return {
        "oneri": int(oneri), "oynanan": len(r), "atlanan": int(atlanan),
        "isaretsiz": int(isaretsiz), "kapanan": len(kapanan),
        "kazanan": kazanan,
        "p": (kazanan / len(kapanan)) if kapanan else 0.0,
        "yatan": yatan, "kar": kar,
        "roi": (kar / yatan) if yatan else 0.0,
        "acik": sum(1 for x in r if x[0] == "acik"),
    }


def son_kuponlar(conn=None, en_cok: int = 40) -> list[dict]:
    """Defterdeki kuponlar — ayaklarıyla, arayüzde göstermek için."""
    kapat = conn is None
    conn = conn or db.connect()
    try:
        kur(conn)
        K = conn.execute(
            "SELECT kupon_id, uretim_ts, tip, ayak, oran, sans, bek_getiri, "
            "       durum, COALESCE(bahis,?), COALESCE(potansiyel,0), "
            "       donen, kar, gerekce, fiyat_sansi, oynandi, "
            "       gercek_bahis, atlama_sebebi, sonuc_notu "
            "FROM ferhan_kupon "
            "ORDER BY uretim_ts DESC LIMIT ?", (BAHIS, en_cok)).fetchall()
        out = []
        for (kid, ts, tip, ayak, oran, sans, bg, durum, bahis, pot,
             donen, kar, gerekce, piy, oynandi, gb, atlama,
             sonuc_notu) in K:
            ay = conn.execute(
                "SELECT a.ev, a.dep, a.market, a.pick, a.oran, a.ajan, "
                "       COALESCE(b.status,'open'), a.gerekce, a.kanit, "
                "       a.kickoff, b.league "
                "FROM ferhan_kupon_ayak a "
                "LEFT JOIN paper_bets b ON CAST(b.bet_id AS TEXT) = a.bet_id "
                "WHERE a.kupon_id = ? ORDER BY a.sira", (kid,)).fetchall()
            out.append({
                "kupon_id": kid, "uretim_ts": ts, "tip": tip,
                "ayak": int(ayak), "oran": float(oran), "sans": float(sans),
                "bek_getiri": float(bg or 0), "durum": durum,
                "fiyat_sansi": float(piy or 0),
                "bahis": float(bahis or BAHIS), "potansiyel": float(pot or 0),
                "donen": None if donen is None else float(donen),
                "kar": None if kar is None else float(kar),
                "gerekce": gerekce or "",
                # ⚠️ oynandi NULL = İŞARETLENMEDİ = oynanmadı sayılır.
                # Arayüz üçünü ayırt edebilsin diye None korunuyor;
                # 0'a çevirmek "atladım" ile "unuttum"u birleştirirdi.
                "oynandi": None if oynandi is None else int(oynandi),
                "gercek_bahis": None if gb is None else float(gb),
                "atlama_sebebi": atlama or "",
                "sonuc_notu": sonuc_notu or "",
                # kickoff ve lig KUPON FİŞİ için: iddaa kuponunda her
                # ayağın saati ve ligi yazar; onlar olmadan fiş bir
                # bahis kuponuna benzemiyor.
                "ayaklar": [{"ev": e, "dep": d, "market": m, "pick": p,
                             "oran": float(o or 0), "ajan": aj, "durum": st,
                             "gerekce": gk or "", "kanit": bool(kn),
                             "kickoff": ko, "lig": lg or ""}
                            for e, d, m, p, o, aj, st, gk, kn, ko, lg in ay]})
        return out
    finally:
        if kapat:
            conn.close()


# ----------------------------------------------------------------------
# KUPON KARTI — "oynasaydık tutar mıydı" + "niye tutmadı"
# ----------------------------------------------------------------------
# Kullanıcı (06.12.2026), ölçümün tanımı:
#   "1- Kuponu yapıyorsun bana oyna diyorsun ya, ben oynasam da oynamasam
#    da bu kuponu oynasaydık tutar mıydı tutmaz mıydı? Bunu ölçüp geleceğe
#    veri taşımak için ajanlarda maç bazlı tuttuğumuzu kupon için yapacağız
#    2- Kuponları da ajanlardaki karta benzer ama biraz daha detaylı...
#    3- Gerekçesi oluştururken de yapıyoruz ya, sonrasında niye tutmadı
#    gerekçesi de olmalı."
#
# ⚠️ ÖLÇÜM OYNAMAYA BAĞLI DEĞİL. sonuclandir() zaten `oynandi` alanına
# BAKMADAN her kuponu kapatır; yani defterdeki 1300+ kuponun hepsi
# "oynasaydık ne olurdu" sorusunun cevabını taşıyor. Para muhasebesi
# (oynandi=1) bundan AYRI durur — ikisini karıştırmak ölçümü 4 kupona
# düşürürdü. hipotez_karnesi() ikisini yan yana ama ayrı gösterir.


def _ayak_sicili(conn) -> dict:
    """(ajan · pazar · seçim) başına ÖLÇÜLEN ayak sicili.

    ⚠️ Kartın asıl değeri bu. Ayağın yanında modelin İDDİASI (p) değil,
    o ajanın o pazarda gerçekleşen isabeti durur. İddia bedava, sicil
    pahalı. Karar veren sayı `carpan` = isabet × ortalama oran: kupon
    EV'si ayakların bu çarpanlarının çarpımıdır, o yüzden 1'in altındaki
    her ayak kuponu matematiksel olarak aşağı çeker — olasılığı yüksek
    görünse bile.
    """
    # ⚠️ TEKİL BAHİS SAYILIR, AYAK SAYILMAZ. Aynı bahis birçok kuponda
    # tekrar eder (defterde 4,6 kat, bir çiftte 12,8 kata kadar). Ayakla
    # saymak isabet oranını bozmaz ama kanıtı kat kat şişirir.
    r = conn.execute(
        "SELECT ajan, market, pick, COUNT(*), SUM(kz), AVG(oran) FROM ("
        "  SELECT bet_id, MIN(ajan) ajan, MIN(market) market, "
        "         MIN(pick) pick, AVG(oran) oran, "
        "         MAX(CASE WHEN sonuc = 'won' THEN 1 ELSE 0 END) kz "
        "  FROM ferhan_kupon_ayak WHERE sonuc IN ('won','lost') "
        # ⚠️ ") t" ŞART — PostgreSQL FROM içindeki altsorguya TAKMA AD
        # zorunlu kılar, SQLite kılmaz. Aliassız yazılınca yerelde
        # çalışıp ÜRETİMDE patlıyordu (06.12.2026: analiz sayfasının iki
        # bölümü canlıda sessizce boş kaldı).
        "  GROUP BY bet_id) t GROUP BY ajan, market, pick").fetchall()
    out = {}
    for ajan, mkt, pick, n, kaz, ort in r:
        n, kaz, ort = int(n or 0), int(kaz or 0), float(ort or 0)
        if not n:
            continue
        isabet = kaz / n
        out[(ajan, mkt, pick)] = {
            "n": n, "kazanan": kaz, "isabet": isabet, "ort_oran": ort,
            "carpan": isabet * ort, "yeterli": n >= ASGARI_AYAK}
    return out


def kupon_karti(kupon_id: str, conn=None, sicil: dict = None) -> dict:
    """TEK kuponun tam kartı — ajan kartının kupon karşılığı, daha detaylı.

    Ajan kartı tek bahsi gösterir; kupon kartı birden fazla ayağı, onların
    birbiriyle çarpımını ve kuponu BİTİREN ayağı göstermek zorunda. Üç
    bölüm döner:
      · hipotez  — oynanmasa da hesaplanmış sonuç (asıl ölçüm)
      · ayaklar  — her ayak + dondurulmuş sonucu + ajanın o pazardaki sicili
      · journal  — oynamadan önceki gerekçe · oyundan sonraki sonuç notu
    """
    kapat = conn is None
    conn = conn or db.connect()
    try:
        kur(conn)
        k = conn.execute(
            "SELECT kupon_id, uretim_ts, tip, ayak, oran, sans, fiyat_sansi, "
            "       bek_getiri, durum, sonuc_ts, COALESCE(bahis,?), donen, "
            "       kar, gerekce, sonuc_notu, oynandi, gercek_bahis, "
            "       atlama_sebebi FROM ferhan_kupon WHERE kupon_id = ?",
            (BAHIS, kupon_id)).fetchone()
        if not k:
            return {}
        if sicil is None:
            sicil = _ayak_sicili(conn)
        # Dondurulmuş sonucu oku; henüz donmamışsa (kupon açık) canlı bak.
        A = conn.execute(
            "SELECT a.sira, a.ev, a.dep, a.market, a.pick, a.oran, a.p, "
            "       a.ajan, a.kickoff, a.gerekce, a.kanit, a.kenar, "
            "       COALESCE(a.sonuc, b.status, 'open'), b.league, "
            "       b.home_score, b.away_score "
            "FROM ferhan_kupon_ayak a "
            "LEFT JOIN paper_bets b ON CAST(b.bet_id AS TEXT) = a.bet_id "
            "WHERE a.kupon_id = ? ORDER BY a.sira", (kupon_id,)).fetchall()
    finally:
        if kapat:
            conn.close()

    (kid, ts, tip, ayak, oran, sans, piy, bg, durum, sts, bahis, donen,
     kar, gerekce, sonuc_notu, oynandi, gb, atlama) = k
    oran = float(oran or 0)
    bahis = float(bahis or BAHIS)

    ayaklar, carpim, kiran = [], 1.0, []
    for (sira, ev, dep, mkt, pick, ao, ap, ajan, ko, agk, kanit, kenar,
         asonuc, lig, hs, as_) in A:
        sc = sicil.get((ajan, mkt, pick), {})
        ao = float(ao or 0)
        if sc.get("carpan"):
            carpim *= sc["carpan"]
        d = {"sira": int(sira or 0), "ev": ev or "", "dep": dep or "",
             "market": mkt or "", "pick": pick or "", "oran": ao,
             "p": float(ap or 0), "ajan": ajan or "?", "kickoff": ko,
             "lig": lig or "", "gerekce": agk or "",
             "kanit": bool(kanit), "kenar": float(kenar or 0),
             "sonuc": asonuc or "open",
             "skor": (None if hs is None or as_ is None
                      else f"{int(hs)}-{int(as_)}"),
             # ajanın bu pazardaki ÖLÇÜLEN sicili (yoksa boş sözlük)
             "sicil": sc,
             # modelin iddiası ile ölçülen isabetin farkı
             "iddia_fark": (float(ap or 0) - sc["isabet"]) if sc else None}
        if d["sonuc"] == "lost":
            kiran.append(d)
        ayaklar.append(d)

    # ── HİPOTEZ: oynanmış olsa ne olurdu ──────────────────────────────
    # ⚠️ Standart bahisle hesaplanır (BAHIS), gerçek para değil. Gerçek
    # para yalnız oynandi=1 kuponlarda anlamlı; ikisi ayrı sütun.
    bitti = durum in ("kazandi", "kaybetti", "iptal")
    if durum == "kazandi":
        h_donen = bahis * oran
    elif durum == "iptal":
        h_donen = bahis
    elif durum == "kaybetti":
        h_donen = 0.0
    else:
        h_donen = None
    hipotez = {
        "bitti": bitti, "durum": durum,
        "bahis": bahis, "donen": h_donen,
        "kar": None if h_donen is None else h_donen - bahis,
        "getiri": None if h_donen is None else (h_donen - bahis) / bahis,
        # söylenen şans vs kuponun oranının gerektirdiği isabet
        "soylenen": float(sans or 0),
        "basabas": (1.0 / oran) if oran > 1 else 0.0,
        # ölçülen ayak sicillerinden kurulan çarpım: kuponun KANITA
        # dayalı şansı. Modelin söylediğinden sapıyorsa kart bunu gösterir.
        "sicil_carpani": carpim if carpim != 1.0 else None,
        "kacan_ayak": len(kiran), "toplam_ayak": len(ayaklar)}

    return {
        "kupon_id": kid, "uretim_ts": ts, "tip": tip,
        "ayak": int(ayak or 0), "oran": oran,
        "sans": float(sans or 0), "fiyat_sansi": float(piy or 0),
        "bek_getiri": float(bg or 0), "durum": durum, "sonuc_ts": sts,
        "ayaklar": ayaklar, "kiran_ayaklar": kiran, "hipotez": hipotez,
        # ── JOURNAL: iki yakası ───────────────────────────────────────
        "journal": {"once": gerekce or "", "sonra": sonuc_notu or ""},
        # ── GERÇEK PARA: ölçümden AYRI ────────────────────────────────
        "gercek": {"oynandi": None if oynandi is None else int(oynandi),
                   "bahis": None if gb is None else float(gb),
                   "donen": None if donen is None else float(donen),
                   "kar": None if kar is None else float(kar),
                   "atlama_sebebi": atlama or ""}}


def geriye_doldur(conn=None) -> dict:
    """Kapanmış geçmişe ayak sonucunu ve sonuç notunu SONRADAN yaz.

    ⚠️ Gerekli, çünkü iki alan da sonradan eklendi: defterde kapanmış
    1300+ kupon var ama hiçbirinde ne dondurulmuş ayak sonucu ne de
    "niye tutmadı" notu yoktu. Geçmişi doldurmazsak ölçüm yalnız
    bugünden sonrasını görür — oysa kanıtın çoğu geçmişte.

    Yalnız EKSİK olanı yazar; var olanı EZMEZ (not elle düzeltilmişse
    kaybolmasın).
    """
    kapat = conn is None
    conn = conn or db.connect()
    try:
        kur(conn)
        # 1) Ayak sonuçlarını dondur — kapanmış kuponların ayakları.
        ay = conn.execute(
            "SELECT a.kupon_id, a.sira, b.status "
            "FROM ferhan_kupon_ayak a "
            "JOIN ferhan_kupon k ON k.kupon_id = a.kupon_id "
            "LEFT JOIN paper_bets b ON CAST(b.bet_id AS TEXT) = a.bet_id "
            "WHERE a.sonuc IS NULL "
            "AND k.durum IN ('kazandi','kaybetti','iptal')").fetchall()
        simdi = _ts()
        for kid, sira, st in ay:
            conn.execute("UPDATE ferhan_kupon_ayak SET sonuc = ?, "
                         "sonuc_ts = ? WHERE kupon_id = ? AND sira = ?",
                         ((st or "open"), simdi, kid, sira))
        conn.commit()
        # 2) Sonuç notlarını yaz — notu olmayan kapanmış kuponlar.
        # ⚠️ BELİRSİZ AJAN ETİKETİ OLAN NOTLAR DA YENİLENİR. Not ilk
        # yazıldığında ajan adı `split("_")[0]` ile kısaltılıyordu;
        # KUPON_MASTER_V1 · KUPON_IKIZ_V1 · KUPON_GENIS_V1 üçü birden
        # "[KUPON]" oluyordu. İkiz, Master'ın KONTROL ikizi olduğu için
        # ikisini aynı göstermek kontrol deneyini okunamaz kılıyordu.
        # Bu süzgeç kendi kendini tüketir: bir geçişten sonra eşleşme
        # kalmaz. (Adı tam "KUPON" olan bir ajan yok.)
        K = conn.execute(
            "SELECT kupon_id, durum, oran, COALESCE(bahis,?), donen "
            "FROM ferhan_kupon WHERE durum IN ('kazandi','kaybetti','iptal') "
            "AND (sonuc_notu IS NULL OR sonuc_notu = '' "
            "     OR sonuc_notu LIKE '%[KUPON]%')",
            (BAHIS,)).fetchall()
        for kid, durum, oran, bahis, donen in K:
            b = float(bahis or BAHIS)
            if donen is None:
                donen = (b * float(oran or 0) if durum == "kazandi"
                         else b if durum == "iptal" else 0.0)
            not_ = _sonuc_notu(conn, kid, durum, oran, b, donen)
            if not_:
                conn.execute("UPDATE ferhan_kupon SET sonuc_notu = ?, "
                             "donen = COALESCE(donen, ?), "
                             "kar = COALESCE(kar, ?) WHERE kupon_id = ?",
                             (not_, donen, float(donen) - b, kid))
        conn.commit()
        return {"ayak": len(ay), "not": len(K)}
    finally:
        if kapat:
            conn.close()


def kendi_testi() -> list[str]:
    """Uçtan uca geçici SQLite üzerinde: kaydet → sonuçlandır → karne."""
    import os
    import sqlite3
    import tempfile
    hata = []
    yol = Path(tempfile.gettempdir()) / f"fk_test_{os.getpid()}.db"
    try:
        yol.unlink()
    except Exception:
        pass
    try:
        c = sqlite3.connect(str(yol))
        # ⚠️ Sahte paper_bets GERÇEK şemanın okunan sütunlarını
        # taşımalı. Eksik sütun bırakmak kendi testini uydurma bir
        # şemaya karşı koşturur: son_kuponlar'a `league` eklendiğinde
        # test "no such column" ile düştü — doğru davranış, ama stub
        # şema ile gerçek şema ayrışırsa test ürünü değil kendini sınar.
        # kupon_karti skoru da okuyor (kartta "2-1" yazması için):
        # stub şema gerçek şemanın OKUNAN her sütununu taşımalı.
        c.execute("CREATE TABLE paper_bets (bet_id TEXT, status TEXT, "
                  "league TEXT, home_score INTEGER, away_score INTEGER)")
        for bid, st in (("1", "won"), ("2", "won"), ("3", "lost"),
                        ("4", "open"), ("5", "void"), ("6", "void")):
            c.execute("INSERT INTO paper_bets VALUES (?,?,?,?,?)",
                      (bid, st, "ALL", 2, 1))
        c.commit()
        kur(c)

        def _k(ayak_ids, sans):
            return {"ayak": len(ayak_ids), "oran": 1 / sans, "sans": sans,
                    "fiyat_sansi": sans, "bek_getiri": 1.0,
                    "ayaklar": [{"bet_id": b, "mac_id": b, "market": "1X2",
                                 "pick": "1", "oran": 2.0, "p": 0.5,
                                 "ajan": "A"} for b in ayak_ids]}
        K = [_k(["1", "2"], 0.5), _k(["1", "3"], 0.5),
             _k(["1", "4"], 0.5), _k(["5", "6"], 0.5)]
        n = kaydet(K, "normal", c)
        if n != 4:
            hata.append(f"4 kupon yazılmalı, {n}")
        if kaydet(K, "normal", c) != 0:
            hata.append("aynı kupon ikinci kez yazıldı")
        s = sonuclandir(c)
        for ad, bek in (("kazandi", 1), ("kaybetti", 1), ("iptal", 1),
                        ("acik", 1)):
            if s[ad] != bek:
                hata.append(f"{ad} {bek} olmalı, {s[ad]}")
        # PARA: 100 TL standart · oran 2,00 → kazanan 200 döner (+100),
        # kaybeden 0 (−100), iptal bahsi geri verir (0).
        para = {d: (dn, kr_) for d, dn, kr_ in c.execute(
            "SELECT durum, donen, kar FROM ferhan_kupon "
            "WHERE durum <> 'acik'").fetchall()}
        for d, bek_donen, bek_kar in (("kazandi", 200.0, 100.0),
                                      ("kaybetti", 0.0, -100.0),
                                      ("iptal", 100.0, 0.0)):
            got = para.get(d)
            if not got or abs(got[0] - bek_donen) > 1e-6                     or abs(got[1] - bek_kar) > 1e-6:
                hata.append(f"{d}: dönen/kâr {got} olmalı "
                            f"({bek_donen}, {bek_kar})")
        kr = karne(c)
        if abs(kr.get("toplam_kar", 0) - 0.0) > 1e-6:
            hata.append(f"toplam kâr 0 olmalı (bir kazanan bir kaybeden), "
                        f"{kr.get('toplam_kar')}")
        if abs(kr.get("toplam_yatan", 0) - 200.0) > 1e-6:
            hata.append(f"toplam yatan 200 olmalı, {kr.get('toplam_yatan')}")
        if kr["sonuclanan"] != 2:
            hata.append(f"karnede 2 kupon olmalı (iptal/açık sayılmaz), "
                        f"{kr['sonuclanan']}")
        sat = kr["satirlar"][0] if kr["satirlar"] else {}
        if sat and abs(sat["gercek"] - 0.5) > 1e-9:
            hata.append(f"gerçek isabet 0,50 olmalı, {sat['gercek']}")
        if kr["acik"] != 1:
            hata.append(f"açık kupon 1 olmalı, {kr['acik']}")
        if len(son_kuponlar(c)) != 4:
            hata.append("son_kuponlar 4 satır döndürmeli")
        # ── OYNANDI / ATLANDI ────────────────────────────────────────
        # İşaretlenmeyen kupon OYNANMAMIŞ sayılır; para hesabına girmez.
        p0 = para_karnesi(c)
        if p0["oynanan"] != 0:
            hata.append("işaretlenmemiş kupon oynanmış sayıldı")
        if p0["isaretsiz"] != 4:
            hata.append(f"işaretsiz sayısı 4 olmalı, {p0['isaretsiz']}")
        kid = [x["kupon_id"] for x in son_kuponlar(c)
               if x["durum"] == "kazandi"][0]
        if not isaretle(kid, True, 250.0, conn=c):
            hata.append("işaretleme başarısız")
        p1 = para_karnesi(c)
        if p1["oynanan"] != 1 or p1["kapanan"] != 1:
            hata.append(f"oynanan 1 olmalı: {p1['oynanan']}/{p1['kapanan']}")
        # oran 2,00 · gerçek bahis 250 → kâr +250, ROI +%100
        if abs(p1["kar"] - 250.0) > 1e-6:
            hata.append(f"gerçek bahisle kâr 250 olmalı, {p1['kar']}")
        if abs(p1["yatan"] - 250.0) > 1e-6:
            hata.append(f"yatan 250 olmalı, {p1['yatan']}")
        # ATLANDI para hesabına girmemeli
        kid2 = [x["kupon_id"] for x in son_kuponlar(c)
                if x["durum"] == "kaybetti"][0]
        isaretle(kid2, False, sebep="maç saçmaydı", conn=c)
        p2 = para_karnesi(c)
        if p2["kar"] != p1["kar"]:
            hata.append("atlanan kupon para hesabını değiştirdi")
        if p2["atlanan"] != 1:
            hata.append("atlanan sayısı 1 olmalı")
        # ══════════════════════════════════════════════════════════
        # KUPON KARTI ve AYAK SONUCUNUN DONDURULMASI
        # ══════════════════════════════════════════════════════════
        # 1) Ayak sonucu KAPANIŞTA donmuş olmalı. Donmazsa kuponun
        #    tarihi paper_bets'e bağlı kalır; o tablo düzeltilince
        #    geçmiş sessizce değişir.
        donmus = c.execute(
            "SELECT COUNT(*) FROM ferhan_kupon_ayak a "
            "JOIN ferhan_kupon k ON k.kupon_id = a.kupon_id "
            "WHERE k.durum IN ('kazandi','kaybetti','iptal') "
            "AND a.sonuc IS NULL").fetchone()[0]
        if donmus:
            hata.append(f"{donmus} ayağın sonucu kapanışta dondurulmadı")
        # 2) Donmuş değer paper_bets ile AYNI olmalı (kopya değil, kayıt).
        capraz = c.execute(
            "SELECT COUNT(*) FROM ferhan_kupon_ayak a "
            "JOIN paper_bets b ON CAST(b.bet_id AS TEXT) = a.bet_id "
            "WHERE a.sonuc IS NOT NULL AND a.sonuc <> b.status").fetchone()[0]
        if capraz:
            hata.append(f"{capraz} ayakta donmuş sonuç paper_bets'ten farklı")
        # 3) KART: hipotez oynanmış olup olmamasından BAĞIMSIZ.
        #    kid oynandı işaretli, kid2 atlandı; ikisinin de hipotezi
        #    hesaplanmalı — ölçümü işarete bağlamak kanıtı yok eder.
        for _kid, _bek in ((kid, "kazandi"), (kid2, "kaybetti")):
            kk = kupon_karti(_kid, conn=c)
            if not kk:
                hata.append(f"kart boş döndü: {_kid}")
                continue
            H = kk["hipotez"]
            if kk["durum"] != _bek:
                hata.append(f"kart durumu {_bek} olmalı, {kk['durum']}")
            if not H["bitti"]:
                hata.append("kapanmış kuponun hipotezi bitmemiş sayıldı")
            # Standart bahisle: kazanan 100×2,00=200 · kaybeden 0
            _bd = 200.0 if _bek == "kazandi" else 0.0
            if abs(float(H["donen"] or 0) - _bd) > 1e-6:
                hata.append(f"hipotez dönen {_bd} olmalı, {H['donen']}")
            # ⚠️ GERÇEK PARA HİPOTEZE KARIŞMAMALI. kid 250 TL ile
            # oynandı; hipotez yine 100 TL standart bahisle hesaplanır.
            if abs(H["bahis"] - BAHIS) > 1e-6:
                hata.append(f"hipotez standart bahisle hesaplanmalı "
                            f"({BAHIS}), {H['bahis']}")
        # 4) Kaybeden kuponda KIRAN AYAK bulunmalı, kazananda olmamalı.
        k_kayip = kupon_karti(kid2, conn=c)
        if not k_kayip["kiran_ayaklar"]:
            hata.append("kaybeden kuponda kıran ayak bulunamadı")
        if kupon_karti(kid, conn=c)["kiran_ayaklar"]:
            hata.append("kazanan kuponda kıran ayak gösterildi")
        # 5) SONUÇ NOTU yazılmış olmalı ve kaybettiren ayağı ADIYLA
        #    anmalı — "tutmadı" demek bilgi taşımaz.
        if not k_kayip["journal"]["sonra"]:
            hata.append("kaybeden kuponun sonuç notu yazılmadı")
        elif "✗" not in k_kayip["journal"]["sonra"]:
            hata.append("sonuç notu kaybettiren ayağı işaretlemiyor")
        # 6) SİCİL TEKİL BAHİS SAYMALI, AYAK SAYMAMALI. Testte bet_id
        #    "1" üç ayrı kupona girdi (4 ayak toplamı). Sicil 1 saymalı.
        sc = _ayak_sicili(c)
        anahtar = ("A", "1X2", "1")
        if anahtar not in sc:
            hata.append("ayak sicili üretilmedi")
        else:
            # kapanmış kuponlardaki tekil bahisler: 1,2,3,5,6 (4 açık)
            # bunlardan won/lost olanlar: 1(won) 2(won) 3(lost) = 3
            if sc[anahtar]["n"] != 3:
                hata.append(
                    f"sicil TEKİL BAHİS saymalı (3), {sc[anahtar]['n']} "
                    f"saydı — ayakla sayınca kanıt şişer")
        # 7) GERİYE DOLDURMA: sonucu silinmiş ayağı yeniden yazmalı.
        c.execute("UPDATE ferhan_kupon_ayak SET sonuc = NULL "
                  "WHERE kupon_id = ?", (kid2,))
        c.execute("UPDATE ferhan_kupon SET sonuc_notu = '' "
                  "WHERE kupon_id = ?", (kid2,))
        c.commit()
        gd = geriye_doldur(c)
        if not gd["ayak"] or not gd["not"]:
            hata.append(f"geriye_doldur eksik çalıştı: {gd}")
        if c.execute("SELECT COUNT(*) FROM ferhan_kupon_ayak WHERE "
                     "kupon_id = ? AND sonuc IS NULL",
                     (kid2,)).fetchone()[0]:
            hata.append("geriye_doldur ayak sonucunu yazmadı")

        # ⚠️ Kalibrasyon karnesi oynamadan BAĞIMSIZ olmalı
        kr3 = karne(c)
        if kr3["sonuclanan"] != 2:
            hata.append("kalibrasyon karnesi oynama durumundan etkilendi "
                        "— iki ölçü ayrı kalmalı")
        # ESKİ FORMÜL SÜRÜMÜ karneye GİRMEMELİ. Üretimde sürüm 1 ile
        # yazılmış satırlar var; süzgeç çalışmazsa formül değişikliği
        # "kalibrasyon bozuk" diye raporlanır.
        c.execute("INSERT INTO ferhan_kupon (kupon_id, uretim_ts, tip, ayak, "
                  "oran, sans, fiyat_sansi, bek_getiri, durum, surum) "
                  "VALUES ('eski1','2026-01-01','normal',1,2.0,0.95,0.95,"
                  "1.9,'kazandi',1)")
        c.execute("INSERT INTO ferhan_kupon_ayak (kupon_id, sira, bet_id) "
                  "VALUES ('eski1',0,'1')")
        c.commit()
        kr2 = karne(c)
        if kr2["sonuclanan"] != 2:
            hata.append(f"eski sürüm karneye girdi: {kr2['sonuclanan']} "
                        f"(2 olmalı)")
        if kr2.get("eski_surum") != 1:
            hata.append(f"eski sürüm sayısı 1 olmalı, {kr2.get('eski_surum')}")
        c.close()
    except Exception as e:
        hata.append(f"{type(e).__name__}: {e}")
    finally:
        try:
            yol.unlink()
        except Exception:
            pass
    return hata


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    h = kendi_testi()
    print("kendi testi:", "TEMİZ" if not h else f"{len(h)} sorun")
    for x in h:
        print("  ", x)
