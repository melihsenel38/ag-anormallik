"""Karşılaştırılan üç anormallik yaklaşımı.

Hepsi aynı arayüze sahiptir:
    m.fit(egitim)        -> yalnızca normal pencerelerle eğitilir
    m.puan(tablo)        -> her satır için anormallik puanı (büyük = daha anormal)

Puanlar yöntemler arasında doğrudan karşılaştırılmaz; her yöntemin alarm eşiği
doğrulama verisinde ayrıca seçilir (bkz. degerlendirme.esik_sec).

1. SabitEsik     : her özellik için eğitimdeki yüksek yüzdelik değeri sınır
                   kabul edilir; puan = sınırın en çok aşıldığı özelliğin oranı.
2. OrtakIF       : bütün cihazların pencereleriyle tek bir Isolation Forest.
3. CihazBazliIF  : yeterli geçmişi olan her cihaz için ayrı Isolation Forest;
                   geçmişi yetersiz veya yeni cihazlar ortak modelle puanlanır.
                   Cihaz puanları, kendi eğitim puanlarının dağılımına göre
                   ölçeklenir; böylece tek bir küresel eşik uygulanabilir.

IP adresi yalnızca satırları cihaza göre gruplamak için kullanılır; modele
özellik olarak verilmez.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from features import OZELLIKLER


def _x(tablo: pd.DataFrame) -> np.ndarray:
    # Bayt ve sayı özellikleri çok çarpık dağılır; log1p ölçeği dengeler.
    return np.log1p(tablo[OZELLIKLER].to_numpy(dtype=float).clip(min=0))


class SabitEsik:
    ad = "sabit_esik"

    def __init__(self, yuzdelik: float = 99.0):
        self.yuzdelik = yuzdelik

    def fit(self, egitim: pd.DataFrame):
        x = _x(egitim)
        # Sıfır sınır bölmeyi bozmasın diye küçük bir taban eklenir.
        self.sinir = np.percentile(x, self.yuzdelik, axis=0) + 1e-3
        return self

    def puan(self, tablo: pd.DataFrame) -> np.ndarray:
        return (_x(tablo) / self.sinir).max(axis=1)


def _if(seed: int) -> IsolationForest:
    return IsolationForest(n_estimators=200, max_samples=256,
                           random_state=seed, n_jobs=-1)


class OrtakIF:
    ad = "ortak_if"

    def __init__(self, seed: int = 0):
        self.seed = seed

    def fit(self, egitim: pd.DataFrame):
        self.model = _if(self.seed).fit(_x(egitim))
        return self

    def puan(self, tablo: pd.DataFrame) -> np.ndarray:
        return -self.model.score_samples(_x(tablo))


class CihazBazliIF:
    ad = "cihaz_bazli_if"

    def __init__(self, min_pencere: int = 200, seed: int = 0):
        self.min_pencere = min_pencere
        self.seed = seed

    @staticmethod
    def _olcek(egitim_puan: np.ndarray):
        # Cihazın kendi eğitim puanlarının medyanı ve 99. yüzdeliği ile ölçekleme.
        med, ust = np.median(egitim_puan), np.percentile(egitim_puan, 99)
        return med, max(ust - med, 1e-6)

    def fit(self, egitim: pd.DataFrame):
        self.ortak = OrtakIF(self.seed).fit(egitim)
        self.ortak_olcek = self._olcek(self.ortak.puan(egitim))
        self.cihaz_model = {}
        for cihaz, alt in egitim.groupby("cihaz"):
            if len(alt) >= self.min_pencere:
                m = _if(self.seed).fit(_x(alt))
                self.cihaz_model[cihaz] = (m, self._olcek(-m.score_samples(_x(alt))))
        return self

    def puan(self, tablo: pd.DataFrame) -> np.ndarray:
        med, olc = self.ortak_olcek
        sonuc = (self.ortak.puan(tablo) - med) / olc
        for cihaz, (m, (med, olc)) in self.cihaz_model.items():
            maske = (tablo["cihaz"] == cihaz).to_numpy()
            if maske.any():
                sonuc[maske] = (-m.score_samples(_x(tablo[maske])) - med) / olc
        return sonuc
