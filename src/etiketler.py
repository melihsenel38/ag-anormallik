"""CICIDS2017 etiketlerini Zeek bağlantılarına ve pencerelere eşler.

Etiketler YALNIZCA değerlendirmede kullanılır; modele verilmez.

Eşleştirme kuralı:
- Etiketli CSV'de saldırı (Label != BENIGN) akışlarından (adres çifti, dakika)
  kümesi çıkarılır. Çift yönsüzdür: CICFlowMeter bazı akışlarda yönü ters
  yazar (ör. Bot'ta kaynak bazen dış C&C adresi görünür).
- Bir Zeek bağlantısı, adres çifti aynı dakikada veya ±tolerans dakika
  içinde bir saldırı akışında geçiyorsa o saldırı türüyle etiketlenir.
- Bir pencere, içinde en az bir saldırı bağlantısı varsa saldırı penceresidir.

Bilinen veri sorunları (raporda belirtilmeli):
- CSV zaman damgaları yerel saattir (ADT, UTC-3), dakika çözünürlüğündedir
  ve 12 saatlik biçimde AM/PM içermez: kayıt 09:00-17:00 arası olduğundan
  saat < 8 ise 12 eklenir.
- Etiketlerde yayımlanmış hatalar vardır: Engelen, Rimmer, Joosen (2021),
  "Troubleshooting an Intrusion Detection Dataset: the CICIDS2017 Case Study".
"""
from pathlib import Path

import numpy as np
import pandas as pd

YEREL_UTC_FARK_SN = 3 * 3600  # ADT = UTC-3


def _utc_dakika(ts_metin: pd.Series) -> pd.Series:
    t = pd.to_datetime(ts_metin.str.strip(), format="%d/%m/%Y %H:%M", errors="coerce")
    eksik = t.isna()
    if eksik.any():  # bazı dosyalar saniyeli
        t[eksik] = pd.to_datetime(ts_metin[eksik].str.strip(),
                                  format="%d/%m/%Y %H:%M:%S", errors="coerce")
    t = t.where(t.dt.hour >= 8, t + pd.Timedelta(hours=12))
    epoch = (t - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)
    return (epoch + YEREL_UTC_FARK_SN) // 60


def saldiri_akislari(csv_yollari) -> pd.DataFrame:
    """(a, b, dakika, tur) tablosu; a < b olacak şekilde sıralı çift."""
    parcalar = []
    for yol in csv_yollari:
        d = pd.read_csv(yol, encoding="latin-1", low_memory=False,
                        usecols=lambda c: c.strip() in {"Source IP", "Destination IP", "Timestamp", "Label"})
        d.columns = d.columns.str.strip()
        d = d[d["Label"].str.strip() != "BENIGN"].dropna(subset=["Source IP"])
        if d.empty:
            continue
        a = np.minimum(d["Source IP"].values.astype(str), d["Destination IP"].values.astype(str))
        b = np.maximum(d["Source IP"].values.astype(str), d["Destination IP"].values.astype(str))
        parcalar.append(pd.DataFrame({
            "a": a, "b": b, "dakika": _utc_dakika(d["Timestamp"]).values,
            "tur": d["Label"].str.strip().values,
        }))
    if not parcalar:
        return pd.DataFrame(columns=["a", "b", "dakika", "tur"])
    return pd.concat(parcalar).drop_duplicates().reset_index(drop=True)


# Etiket düzeltmesi (isteğe bağlı, raporda iki sürüm de verilir):
# CICIDS2017 belgelerine göre Cuma günü Bot (Ares) C&C sunucusu 205.174.165.73,
# enfekte makineler 192.168.10.5/.8/.9/.14/.15'tir. Resmî CSV'ler bu çiftlerin
# öğleden sonraki bağlantılarını BENIGN işaretler; oysa Zeek kayıtları C&C
# trafiğinin 17:00'ye kadar sürdüğünü gösterir. Düzeltilmiş sürümde bu çiftler
# arasındaki bütün bağlantılar Bot sayılır.
BOT_CC = "205.174.165.73"
BOT_KURBANLAR = {"192.168.10.5", "192.168.10.8", "192.168.10.9",
                 "192.168.10.14", "192.168.10.15"}


def bot_duzeltmesi(conn: pd.DataFrame, bag_etiket: pd.Series) -> pd.Series:
    oh, rh = conn["id.orig_h"].astype(str), conn["id.resp_h"].astype(str)
    cift = ((oh.isin(BOT_KURBANLAR) & (rh == BOT_CC)) |
            (rh.isin(BOT_KURBANLAR) & (oh == BOT_CC)))
    return bag_etiket.where(~cift, "Bot")


def baglantilari_etiketle(conn: pd.DataFrame, akislar: pd.DataFrame,
                          tolerans_dk: int = 1) -> pd.Series:
    """Her Zeek bağlantısı için saldırı türü; normal ise boş (NaN)."""
    oh, rh = conn["id.orig_h"].astype(str).values, conn["id.resp_h"].astype(str).values
    anahtar = pd.DataFrame({
        "a": np.minimum(oh, rh), "b": np.maximum(oh, rh),
        "dakika": (conn["ts"] // 60).astype("int64").values,
        "i": np.arange(len(conn)),
    })
    sozluk = {}
    for kayma in range(-tolerans_dk, tolerans_dk + 1):
        k = akislar.assign(dakika=akislar["dakika"] + kayma)
        for (a, b, dk), tur in k.groupby(["a", "b", "dakika"])["tur"].first().items():
            sozluk.setdefault((a, b, dk), tur)
    turler = [sozluk.get((a, b, dk)) for a, b, dk in
              zip(anahtar["a"], anahtar["b"], anahtar["dakika"])]
    return pd.Series(turler, index=conn.index, name="saldiri_turu")


def pencere_etiketleri(conn: pd.DataFrame, bag_etiket: pd.Series,
                       pencere_sn: int = 30) -> pd.DataFrame:
    """(cihaz, pencere) -> saldiri (bool), saldiri_turu."""
    d = pd.DataFrame({
        "cihaz": conn["id.orig_h"],
        "pencere": (conn["ts"] // pencere_sn * pencere_sn).astype("int64"),
        "saldiri_turu": bag_etiket,
    }).dropna(subset=["saldiri_turu"])
    e = d.groupby(["cihaz", "pencere"])["saldiri_turu"].agg(lambda s: s.mode().iloc[0])
    return e.reset_index().assign(saldiri=True)
