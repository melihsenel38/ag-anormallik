"""CICIDS2017 deneyi: Pazartesi (normal) ile eğit/doğrula, Cuma ile son test.

Bölümleme (zaman sırası korunur, oturumlar karışmaz):
  eğitim     = Pazartesi ilk `--egitim-saat` saat
  doğrulama  = Pazartesi kalan kısım (eşik burada seçilir)
  son test   = Cuma tamamı (modeller ve eşikler donduruldıktan sonra)

Çıktı: experiments/cicids2017_<tarih>/ altında ayarlar, sonuç tablosu ve
pencere puanları.

    .venv/bin/python src/deney_cicids.py
"""
import argparse
import glob
import json
import platform
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import sklearn

from degerlendirme import esik_sec, metrikler, olaylari_bul
from etiketler import (baglantilari_etiketle, bot_duzeltmesi,
                       pencere_etiketleri, saldiri_akislari)
from features import pencere_ozellikleri
from modeller import CihazBazliIF, OrtakIF, SabitEsik
from zeek_conn import oku

KOK = Path(__file__).resolve().parent.parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pencere", type=int, default=30)
    p.add_argument("--egitim-saat", type=float, default=5.0)
    p.add_argument("--yanlis-alarm", type=float, nargs="+", default=[0.005, 0.01, 0.02])
    p.add_argument("--seed", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    p.add_argument("--min-pencere", type=int, default=200)
    p.add_argument("--etiket", choices=["resmi", "duzeltilmis"], default="resmi",
                   help="duzeltilmis: Bot C&C trafiği gün boyu Bot sayılır")
    a = p.parse_args()

    zeek = KOK / "data/processed/zeek"
    pzt = pencere_ozellikleri(oku(zeek / "monday/conn.log"), a.pencere)
    sinir = pzt["pencere"].min() + a.egitim_saat * 3600
    egitim, dogrulama = pzt[pzt["pencere"] < sinir], pzt[pzt["pencere"] >= sinir]

    cuma_conn = oku(zeek / "friday/conn.log")
    test = pencere_ozellikleri(cuma_conn, a.pencere)
    akis = saldiri_akislari(sorted(glob.glob(str(KOK / "data/raw/cicids2017/etiketler/Friday*.csv"))))
    bag = baglantilari_etiketle(cuma_conn, akis)
    if a.etiket == "duzeltilmis":
        bag = bot_duzeltmesi(cuma_conn, bag)
    etiket = pencere_etiketleri(cuma_conn, bag, a.pencere)
    test = test.merge(etiket, on=["cihaz", "pencere"], how="left")
    test["saldiri"] = test["saldiri"].fillna(False).astype(bool)
    test["olay"] = olaylari_bul(test)
    sure_saat = (cuma_conn["ts"].max() - cuma_conn["ts"].min()) / 3600

    print(f"eğitim {len(egitim)}, doğrulama {len(dogrulama)}, test {len(test)} pencere "
          f"({test['saldiri'].sum()} saldırı, {test['olay'].nunique()} olay)")
    print(test[test["saldiri"]].groupby("saldiri_turu")["cihaz"]
          .agg(["size", lambda s: s.value_counts().head(3).to_dict()]).to_string())

    gecmisli = set(egitim.groupby("cihaz").size().loc[lambda s: s >= a.min_pencere].index)
    test["cihaz_gecmisli"] = test["cihaz"].isin(gecmisli)

    satirlar, puanlar = [], test[["cihaz", "pencere", "saldiri", "saldiri_turu", "olay"]].copy()
    for seed in a.seed:
        for model in (SabitEsik(), OrtakIF(seed), CihazBazliIF(a.min_pencere, seed)):
            if model.ad == "sabit_esik" and seed != a.seed[0]:
                continue  # deterministik; tek kez yeterli
            t0 = time.time()
            model.fit(egitim)
            d_puan, t_puan = model.puan(dogrulama), model.puan(test)
            sure = time.time() - t0
            if seed == a.seed[0]:
                puanlar[model.ad] = t_puan
            for r in a.yanlis_alarm:
                esik = esik_sec(d_puan, r)
                m = metrikler(test, t_puan, esik, sure_saat)
                # Hipotez için: geçmişi olan cihazlardaki yanlış alarmlar ayrıca
                g = test["cihaz_gecmisli"].to_numpy() & ~test["saldiri"].to_numpy()
                m["yanlis_alarm_gecmisli_cihaz"] = int((t_puan[g] > esik).sum())
                satirlar.append({"yontem": model.ad, "seed": seed,
                                 "hedef_yanlis_alarm": r, "sure_sn": round(sure, 1), **m})

    sonuc = pd.DataFrame(satirlar)
    cikti = KOK / "experiments" / f"cicids2017_{a.etiket}_{datetime.now():%Y%m%d_%H%M%S}"
    cikti.mkdir(parents=True)
    sonuc.to_csv(cikti / "sonuclar.csv", index=False)
    puanlar.to_csv(cikti / "test_puanlari.csv", index=False)
    (cikti / "ayarlar.json").write_text(json.dumps({
        **vars(a), "egitim_pencere": len(egitim), "dogrulama_pencere": len(dogrulama),
        "test_pencere": len(test), "test_saldiri_pencere": int(test["saldiri"].sum()),
        "gecmisli_cihaz_sayisi": len(gecmisli), "test_sure_saat": sure_saat,
        "python": sys.version.split()[0], "sklearn": sklearn.__version__,
        "pandas": pd.__version__, "platform": platform.platform(),
    }, indent=2, ensure_ascii=False))

    goster = ["olay_yakalama", "pencere_yakalama", "yanlis_alarm_saat_basi",
              "yanlis_alarm_gecmisli_cihaz", "alarm_precision", "roc_auc",
              "gecikme_medyan_sn"] + [c for c in sonuc.columns if c.startswith("yakalama_")]
    pd.set_option("display.width", 250)
    print(sonuc.groupby(["hedef_yanlis_alarm", "yontem"])[goster].mean().round(3).to_string())
    print(f"\nKaydedildi: {cikti}")


if __name__ == "__main__":
    main()
