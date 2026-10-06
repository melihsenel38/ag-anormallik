"""Bağlantı kayıtlarından cihaz x zaman penceresi özellik tablosu üretir.

Tasarım kararları (raporda belirtilmeli):
- Cihaz = bağlantıyı başlatan adres (id.orig_h). IP yalnızca kayıtları
  gruplamak için kullanılır, modele girdi olarak verilmez.
- Bağlantı, başladığı zamanın (ts) penceresine yazılır. Zeek kaydı bağlantı
  kapanınca yazar; bu yüzden canlı analizde uzun bağlantılar gecikmeli görünür.
- Bayt/paket değerleri bağlantının tamamına aittir, pencereye bölünmez.
- Varsayılan olarak yalnızca etkinlik olan pencereler üretilir;
  bos_pencereleri_doldur=True ile cihazın ilk ve son görüldüğü an arasındaki
  boş pencereler sıfırla doldurulur.
"""
import numpy as np
import pandas as pd

# Bağlantının kurulamadığını veya reddedildiğini gösteren conn_state değerleri.
# Tanım tartışmaya açıktır; raporda gerekçelendirilmeli.
BASARISIZ_DURUMLAR = {"S0", "REJ", "RSTOS0", "RSTRH", "SH", "SHR"}

OZELLIKLER = [
    "baglanti_sayisi", "farkli_hedef_ip", "farkli_hedef_port",
    "gonderilen_bayt", "alinan_bayt", "paket_sayisi",
    "sure_ort", "sure_medyan", "sure_maks",
    "basarisiz_oran", "ara_zaman_ort", "ara_zaman_std",
]


def _ara_zaman(ts: pd.Series) -> pd.Series:
    fark = ts.sort_values().diff().dropna()
    return pd.Series({
        "ara_zaman_ort": fark.mean() if len(fark) else np.nan,
        "ara_zaman_std": fark.std() if len(fark) > 1 else np.nan,
    })


def pencere_ozellikleri(conn: pd.DataFrame, pencere_sn: int = 30,
                        bos_pencereleri_doldur: bool = False) -> pd.DataFrame:
    df = conn.copy()
    df["cihaz"] = df["id.orig_h"]
    df["pencere"] = (df["ts"] // pencere_sn * pencere_sn).astype("int64")
    df["basarisiz"] = df["conn_state"].isin(BASARISIZ_DURUMLAR)
    df["paket"] = df["orig_pkts"].fillna(0) + df["resp_pkts"].fillna(0)

    g = df.groupby(["cihaz", "pencere"])
    tablo = g.agg(
        baglanti_sayisi=("uid", "count"),
        farkli_hedef_ip=("id.resp_h", "nunique"),
        farkli_hedef_port=("id.resp_p", "nunique"),
        gonderilen_bayt=("orig_bytes", "sum"),
        alinan_bayt=("resp_bytes", "sum"),
        paket_sayisi=("paket", "sum"),
        sure_ort=("duration", "mean"),
        sure_medyan=("duration", "median"),
        sure_maks=("duration", "max"),
        basarisiz_oran=("basarisiz", "mean"),
    )
    tablo = tablo.join(g["ts"].apply(_ara_zaman).unstack())

    if bos_pencereleri_doldur:
        parcalar = []
        for cihaz, alt in tablo.groupby(level="cihaz"):
            p = alt.index.get_level_values("pencere")
            tum = pd.MultiIndex.from_product(
                [[cihaz], range(p.min(), p.max() + pencere_sn, pencere_sn)],
                names=["cihaz", "pencere"])
            parcalar.append(alt.reindex(tum))
        tablo = pd.concat(parcalar)
        tablo["baglanti_sayisi"] = tablo["baglanti_sayisi"].fillna(0)

    # Bağlantı yoksa veya süre ölçülemediyse (ör. tek bağlantı) 0 kabul edilir.
    tablo = tablo[OZELLIKLER].fillna(0)
    return tablo.reset_index()
