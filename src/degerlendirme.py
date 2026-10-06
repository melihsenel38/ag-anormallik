"""Eşik seçimi ve metrikler.

- Eşik yalnızca DOĞRULAMA verisinde (tamamı normal) seçilir: hedef yanlış
  alarm oranı r ise eşik = doğrulama puanlarının (1 - r) yüzdeliği.
  Böylece her yöntem aynı yanlış alarm bütçesiyle çalışır.
- Olay: aynı saldırı türündeki saldırı pencereleri, aralarında `olay_bosluk_sn`
  saniyeden uzun boşluk yoksa tek olay sayılır. Olayın en az bir saldırı
  penceresinde alarm varsa olay yakalanmıştır.
- Tespit gecikmesi: olay başlangıcından ilk doğru alarm penceresinin
  başlangıcına kadar geçen süre.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score


def esik_sec(dogrulama_puan: np.ndarray, yanlis_alarm_orani: float) -> float:
    return float(np.quantile(dogrulama_puan, 1 - yanlis_alarm_orani))


def olaylari_bul(test: pd.DataFrame, olay_bosluk_sn: int = 300) -> pd.Series:
    """Her saldırı penceresine bir olay kimliği (tür_sıra) verir."""
    olay = pd.Series(pd.NA, index=test.index, dtype="object")
    for tur, alt in test[test["saldiri"]].groupby("saldiri_turu"):
        p = np.sort(alt["pencere"].unique())
        no = np.concatenate([[0], np.cumsum(np.diff(p) > olay_bosluk_sn)])
        harita = dict(zip(p, no))
        olay[alt.index] = [f"{tur}_{harita[x]}" for x in alt["pencere"]]
    return olay


def metrikler(test: pd.DataFrame, puan: np.ndarray, esik: float,
              sure_saat: float) -> dict:
    alarm = puan > esik
    y = test["saldiri"].to_numpy()
    tp, fp = int((alarm & y).sum()), int((alarm & ~y).sum())
    sonuc = {
        "pencere_yakalama": tp / max(y.sum(), 1),
        "yanlis_alarm_pencere": fp,
        "yanlis_alarm_saat_basi": fp / sure_saat,
        "alarm_precision": tp / max(tp + fp, 1),
        "roc_auc": roc_auc_score(y, puan),
        "ortalama_precision": average_precision_score(y, puan),
    }
    olay = test["olay"]
    yakalanan, gecikme = [], []
    for o, alt in test[olay.notna()].groupby(olay[olay.notna()]):
        a = alarm[test.index.get_indexer(alt.index)]
        yakalanan.append(a.any())
        if a.any():
            gecikme.append(alt["pencere"].to_numpy()[a].min() - alt["pencere"].min())
    sonuc["olay_yakalama"] = float(np.mean(yakalanan)) if yakalanan else np.nan
    sonuc["olay_sayisi"] = len(yakalanan)
    sonuc["gecikme_medyan_sn"] = float(np.median(gecikme)) if gecikme else np.nan
    for tur, alt in test[test["saldiri"]].groupby("saldiri_turu"):
        sonuc[f"yakalama_{tur}"] = float(alarm[test.index.get_indexer(alt.index)].mean())
    return sonuc
