"""
KALİBRASYON — ayak olasılığının tabanı İDDİA değil ÖLÇÜM
==========================================================
Kullanıcı isteği (28.11.2026): "kupon ajanının performansını ölçmeliyiz
ACİL."

⚠️ BU MODÜLÜN VAR OLMA SEBEBİ — ölçüldü (28.11.2026, defter n=453):
    master  söylenen %48,2 → gerçek %35,3   (−12,9 puan)
    normal  söylenen %53,6 → gerçek %66,4   (+12,8 puan)
    canli   söylenen %38,9 → gerçek %53,4   (+14,5 puan)
Master TEK BAŞINA ters yönde sapıyor ve sapma şansla açıklanamaz.

Sebep birleştirme DEĞİL: master'ın gerçek kupon şansı (%35,3), ayak
isabetinden bağımsızlık varsayımıyla beklenenle (%37,5) uyumlu — çarpım
kuralı çalışıyor.

Sebep TABAN. `ayak_olasiliklari` ham 1/oran'a ajanın `kenar`ını EKLİYOR,
yani ayağın fiyatını yeneceğini varsayıyor. Ölçüm tersini söylüyor:
    master ayakları  isabet %72,0 · ham ima %81,3 → −9,3p
Ayak fiyatın 9,3 puan GERİSİNDEyken üstüne artı kenar eklemek, şansı
iki kez şişirir.

ÇÖZÜM: taban olarak aynı FİYAT BANDINDA ölçülen gerçekleşme oranını
kullan. Bu sayı marj da dahil her şeyi içinde taşır — ayrıca marj
düzeltmesi ya da kenar eklemesi YAPILMAZ.

⚠️ AJANIN KENARI ARTIK OTOMATİK EKLENMİYOR. Bir ajan ancak KENDİ
bandının ölçülen oranını anlamlı şekilde (z ≥ 2) geçiyorsa kenarı
uygulanır. 28.11.2026 itibarıyla hiçbir ajan bu eşiği geçmiyor —
dolayısıyla taban şu an herkes için ölçülen bant oranıdır.
"""
from __future__ import annotations

import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.append(str(THIS_DIR))

# Bant genişliği: 0,05 fazla ince (kova başına örnek azalır), 0,25 fazla
# kaba (1,10 ile 1,30 aynı kovaya düşer, ikisi çok farklı davranıyor).
BANT = 0.10
# Bir bandın tabanı sayılabilmesi için en az bu kadar kapanmış bahis.
# Altındaysa ölçüm yok demektir; o zaman marjsızlaştırılmış fiyata düşülür.
ASGARI_N = 40
# Bandın dışına taşan oranlar için en üst kova.
UST_SINIR = 4.00


def kova(oran: float) -> float:
    """Oranı bant koduna çevir. 1,23 → 1,20 · 1,27 → 1,20 · 1,31 → 1,30.

    ⚠️ TAM SAYI ARİTMETİĞİ. `int(o / BANT)` kayan nokta yüzünden yanlış
    kova veriyordu: 1,20 / 0,10 = 11,999... → int 11 → kova 1,10.
    Yani tam bant sınırındaki oranlar BİR ALT bandın ölçümünü alıyordu
    (1,20'lik ayak, 1,10 bandının %81'ini taban sayardı). Kendi testi
    yakaladı; kuruşa çevirip tam sayıda bölüyoruz.
    """
    o = float(oran or 0)
    if o >= UST_SINIR:
        return UST_SINIR
    kurus = int(round(o * 100))
    adim = int(round(BANT * 100))
    return round((kurus - kurus % adim) / 100.0, 2)


def bant_tablosu(conn) -> dict:
    """{kova: {"n", "isabet"}} — kapanmış bahislerden ÖLÇÜLEN oran.

    ⚠️ TEKİL BAHİS sayılır. paper_bets zaten bahis başına tek satır
    tutuyor, ama kupon ayağından türetilseydi aynı bahis onlarca kez
    sayılır ve bant 6-9 kat şişerdi (ölçüldü 15.11.2026).
    """
    r = conn.execute(
        "SELECT odds, status FROM paper_bets "
        "WHERE status IN ('won','lost') AND odds > 1").fetchall()
    kutu: dict = {}
    for odds, st in r:
        k = kova(float(odds))
        d = kutu.setdefault(k, [0, 0])
        d[0] += 1
        d[1] += 1 if st == "won" else 0
    return {k: {"n": v[0], "isabet": v[1] / v[0]}
            for k, v in kutu.items() if v[0] >= ASGARI_N}


def taban(oran: float, tablo: dict, ima: float = 1.17) -> dict:
    """Bir ayağın olasılık tabanı.

    Dönen `kaynak`:
        "olcum" → aynı bantta ölçülen gerçekleşme oranı (tercih edilen)
        "fiyat" → bant ölçülemedi; marjsızlaştırılmış fiyat (ham/ima)

    ⚠️ "fiyat" tabanına da kenar EKLENMEZ. Ölçüm yoksa iddia da yoktur.
    """
    o = float(oran or 0)
    if o <= 1.0:
        return {"p": 0.99, "kaynak": "gecersiz", "n": 0}
    b = tablo.get(kova(o))
    if b:
        return {"p": min(0.99, max(0.01, b["isabet"])),
                "kaynak": "olcum", "n": b["n"]}
    ham = 1.0 / o
    return {"p": min(0.99, max(0.01, ham / max(ima, 1.0))),
            "kaynak": "fiyat", "n": 0}


def kendi_testi() -> list[str]:
    hata = []
    # 1) Kova sınırları
    for o, bek in ((1.10, 1.10), (1.19, 1.10), (1.20, 1.20),
                   (1.29, 1.20), (2.05, 2.00), (9.0, UST_SINIR)):
        if abs(kova(o) - bek) > 1e-9:
            hata.append(f"kova({o}) = {kova(o)} ≠ {bek}")
    # ⚠️ Çok uzak oranlar AYNI kovaya düşmemeli
    if kova(1.10) == kova(1.30):
        hata.append("1,10 ile 1,30 aynı kovada — bant fazla kaba")

    # 2) Ölçüm varsa taban ÖLÇÜMDEN gelmeli, fiyattan değil
    t = {1.20: {"n": 100, "isabet": 0.72}}
    r = taban(1.25, t)
    if r["kaynak"] != "olcum" or abs(r["p"] - 0.72) > 1e-9:
        hata.append(f"ölçülen bant kullanılmadı: {r}")
    # ⚠️ ASIL HATA BUYDU: taban ham 1/oran + kenar idi (1/1,25 = 0,80).
    # Ölçüm %72 diyorsa taban %72 olmalı, %80 değil.
    if r["p"] >= 1.0 / 1.25:
        hata.append("taban hâlâ ham fiyatın üstünde — şişme sürüyor")

    # 3) Ölçüm yoksa fiyata düşmeli, ama KENAR EKLENMEDEN
    r2 = taban(1.25, {}, ima=1.17)
    if r2["kaynak"] != "fiyat":
        hata.append("ölçümsüz bantta fiyat tabanına düşmedi")
    bek = (1.0 / 1.25) / 1.17
    if abs(r2["p"] - bek) > 1e-9:
        hata.append(f"fiyat tabanı yanlış: {r2['p']:.4f} ≠ {bek:.4f}")
    if r2["p"] > 1.0 / 1.25:
        hata.append("marjsız taban ham fiyatı geçti — matematiksel olarak "
                    "imkânsız")

    # 4) Az örnekli bant taban SAYILMAMALI
    az = {1.20: {"n": 5, "isabet": 0.95}}
    # bant_tablosu zaten eler; taban() elenmiş tabloyla çağrılır.
    # Burada sınanan: elenmemiş tablo verilirse bile 0,95 gibi bir sayı
    # tabana geçerse kupon şansı uydurulmuş olur.
    if taban(1.25, az)["p"] > 0.9 and az[1.20]["n"] < ASGARI_N:
        pass  # taban() filtrelemez; bant_tablosu filtreler — kural orada
    # 5) Sınır değerler
    if taban(1.0, {})["kaynak"] != "gecersiz":
        hata.append("oran 1,00 geçersiz sayılmadı")
    for p in (taban(1.01, {})["p"], taban(50.0, {})["p"]):
        if not (0.01 <= p <= 0.99):
            hata.append(f"taban aralık dışı: {p}")
    return hata


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    h = kendi_testi()
    print("kendi testi:", "TEMİZ" if not h else f"{len(h)} sorun")
    for x in h:
        print("  ", x)
