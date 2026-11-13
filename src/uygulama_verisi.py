"""macOS gözlem uygulaması için veri dosyası üretir.

Deneydeki kurulumun aynısı (Pazartesi eğitim/doğrulama, Cuma test, seed 0,
düzeltilmiş etiketler) çalıştırılır ve uygulamanın ihtiyaç duyduğu her şey tek
bir JSON dosyasına yazılır:

- Her test penceresi için üç yöntemin puanı. Puanlar yöntemler arasında
  karşılaştırılabilsin diye "doğrulama yüzdeliği"ne çevrilir: 99.5 değeri, bu
  pencerenin normal günün (Pazartesi doğrulama) pencerelerinin %99.5'inden daha
  anormal olduğu anlamına gelir. %1 bütçenin eşiği bu ölçekte 99'dur.
- Pencere özellikleri ve her cihazın eğitimdeki normal profili (medyan, p99);
  uygulama "gözlenen sapmaları" bunlardan hesaplar.
- Ağ haritası için dakikalık bağlantı özetleri. Dış adresler tek bir "İnternet"
  düğümünde toplanır; Bot C&C sunucusu ayrı gösterilir.
- Gerçek etiketler yalnızca görselleştirme ve karşılaştırma içindir.

    .venv/bin/python src/uygulama_verisi.py
"""
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

from degerlendirme import esik_sec, olaylari_bul
from etiketler import (BOT_CC, baglantilari_etiketle, bot_duzeltmesi,
                       pencere_etiketleri, saldiri_akislari)
from features import OZELLIKLER, pencere_ozellikleri
from modeller import CihazBazliIF, OrtakIF, SabitEsik
from zeek_conn import oku

KOK = Path(__file__).resolve().parent.parent
CIKTI = KOK / "data/processed/uygulama/veri.json"
PENCERE = 30
BUTCELER = [0.005, 0.01, 0.02]
TURLER = ["Bot", "DDoS", "PortScan"]

OZELLIK_ADLARI = {
    "baglanti_sayisi": "Bağlantı sayısı", "farkli_hedef_ip": "Farklı hedef IP",
    "farkli_hedef_port": "Farklı hedef port", "gonderilen_bayt": "Gönderilen bayt",
    "alinan_bayt": "Alınan bayt", "paket_sayisi": "Paket sayısı",
    "sure_ort": "Ort. bağlantı süresi (s)", "sure_medyan": "Medyan bağlantı süresi (s)",
    "sure_maks": "En uzun bağlantı (s)", "tcp_basarisiz_oran": "TCP başarısız oranı",
    "udp_yanitsiz_oran": "UDP yanıtsız oranı", "ara_zaman_ort": "Ort. bağlantı aralığı (s)",
    "ara_zaman_std": "Bağlantı aralığı std (s)",
}

# CICIDS2017 belgelerindeki test ağı topolojisi
ROLLER = {
    "192.168.10.3": "Etki alanı denetleyicisi + DNS (Win Server 2016)",
    "192.168.10.50": "Web sunucusu (Ubuntu 16)",
    "192.168.10.51": "Sunucu (Ubuntu 12)",
    "192.168.10.19": "İstemci (Ubuntu 14.4, 32 bit)",
    "192.168.10.17": "İstemci (Ubuntu 14.4, 64 bit)",
    "192.168.10.16": "İstemci (Ubuntu 16.4, 32 bit)",
    "192.168.10.12": "İstemci (Ubuntu 16.4, 64 bit)",
    "192.168.10.9": "İstemci (Windows 7 Pro)",
    "192.168.10.5": "İstemci (Windows 8.1)",
    "192.168.10.8": "İstemci (Windows Vista)",
    "192.168.10.14": "İstemci (Windows 10, 32 bit)",
    "192.168.10.15": "İstemci (Windows 10, 64 bit)",
    "192.168.10.25": "İstemci (macOS)",
    "192.168.10.1": "Ağ geçidi (iç arayüz)",
    "172.16.0.1": "Güvenlik duvarı / NAT (saldırgan trafiği buradan girer)",
    "172.16.0.2": "Güvenlik duvarı ağı",
    BOT_CC: "Saldırgan makine / Bot C&C sunucusu",
}
INTERNET, YAYIN = "İnternet", "Yayın / çoklu yayın"


def ic_mi(ip: str) -> bool:
    return ip.startswith("192.168.10.") or ip.startswith("172.16.")


def dugum_adi(ip: str) -> str | None:
    if ":" in ip:
        return None  # IPv6 harita dışında
    if ip.startswith(("224.", "239.", "255.")) or ip.endswith(".255"):
        return YAYIN
    if ic_mi(ip) or ip == BOT_CC:
        return ip
    return INTERNET


def yuzdelik(dogrulama: np.ndarray, puan: np.ndarray) -> np.ndarray:
    s = np.sort(dogrulama)
    return 100.0 * np.searchsorted(s, puan, side="right") / len(s)


def main():
    zeek = KOK / "data/processed/zeek"
    pzt = pencere_ozellikleri(oku(zeek / "monday/conn.log"), PENCERE)
    sinir = pzt["pencere"].min() + 5 * 3600
    egitim, dogrulama = pzt[pzt["pencere"] < sinir], pzt[pzt["pencere"] >= sinir]

    conn = oku(zeek / "friday/conn.log")
    akis = saldiri_akislari(sorted(glob.glob(str(KOK / "data/raw/cicids2017/etiketler/Friday*.csv"))))
    bag = bot_duzeltmesi(conn, baglantilari_etiketle(conn, akis))
    test = pencere_ozellikleri(conn, PENCERE).merge(
        pencere_etiketleri(conn, bag, PENCERE), on=["cihaz", "pencere"], how="left")
    test["saldiri"] = test["saldiri"].fillna(False).astype(bool)
    test["olay"] = olaylari_bul(test)
    test = test.sort_values(["pencere", "cihaz"]).reset_index(drop=True)

    yontemler, puanlar, esikler = [], {}, {}
    for m in (SabitEsik(), OrtakIF(0), CihazBazliIF(200, 0)):
        m.fit(egitim)
        d = m.puan(dogrulama)
        puanlar[m.ad] = np.round(yuzdelik(d, m.puan(test)), 2).tolist()
        esikler[m.ad] = [round(100 * (1 - r), 2) for r in BUTCELER]
        yontemler.append(m.ad)
        print(f"{m.ad}: hazır")

    t0 = int(conn["ts"].min() // 60 * 60)
    t1 = int(conn["ts"].max())

    # Cihazlar (pencere sahibi adresler)
    gecmisli = set(egitim.groupby("cihaz").size().loc[lambda s: s >= 200].index)
    cihaz_list = sorted(test["cihaz"].unique(), key=lambda ip: (not ic_mi(ip), ":" in ip, ip))
    cihaz_no = {ip: i for i, ip in enumerate(cihaz_list)}

    # Ağ düğümleri
    conn["a"] = conn["id.orig_h"].map(dugum_adi)
    conn["b"] = conn["id.resp_h"].map(dugum_adi)
    k = conn.dropna(subset=["a", "b"]).copy()
    dugumler = sorted(set(k["a"]) | set(k["b"]),
                      key=lambda d: (d in (INTERNET, YAYIN), d == BOT_CC, not ic_mi(d),
                                     tuple(int(x) for x in d.split(".")) if d[0].isdigit() else (0,)))
    dugum_no = {d: i for i, d in enumerate(dugumler)}

    # Dakikalık bağlantı özetleri
    k["dk"] = ((k["ts"] - t0) // 60).astype(int)
    k["bayt"] = k["orig_bytes"].fillna(0) + k["resp_bytes"].fillna(0)
    k["tur"] = bag.loc[k.index].map({t: i for i, t in enumerate(TURLER)}).fillna(-1).astype(int)
    g = k.groupby(["dk", "a", "b"]).agg(n=("uid", "size"), bayt=("bayt", "sum"),
                                          tur=("tur", "max")).reset_index()
    akislar = [[int(r.dk), dugum_no[r.a], dugum_no[r.b], int(r.n), int(r.bayt), int(r.tur)]
               for r in g.itertuples()]

    # Normal profil (eğitim): cihaz bazlı ve genel
    def profil(df):
        return {"medyan": [round(float(x), 4) for x in df[OZELLIKLER].median()],
                "p99": [round(float(x), 4) for x in df[OZELLIKLER].quantile(0.99)]}
    taban = {"_genel": profil(egitim)}
    for ip, alt in egitim.groupby("cihaz"):
        if ip in cihaz_no and len(alt) >= 30:
            taban[ip] = profil(alt)

    olaylar = []
    for o, alt in test[test["olay"].notna()].groupby("olay"):
        olaylar.append({"tur": alt["saldiri_turu"].iloc[0], "bas": int(alt["pencere"].min()) - t0,
                        "son": int(alt["pencere"].max()) + PENCERE - t0,
                        "cihazlar": sorted(alt["cihaz"].unique().tolist())})

    deney = {}
    for etiket in ("duzeltilmis", "resmi"):
        d = sorted(glob.glob(str(KOK / f"experiments/cicids2017_{etiket}_*")))[-1]
        s = pd.read_csv(Path(d) / "sonuclar.csv")
        ort = s.groupby(["hedef_yanlis_alarm", "yontem"]).mean(numeric_only=True).reset_index()
        deney[etiket] = [{"butce": r.hedef_yanlis_alarm, "yontem": r.yontem,
                          "yanlis_alarm_saat": round(r.yanlis_alarm_saat_basi, 2),
                          "kesinlik": round(r.alarm_precision, 3), "roc_auc": round(r.roc_auc, 3),
                          **{t: round(getattr(r, f"yakalama_{t}"), 3) for t in TURLER}}
                         for r in ort.itertuples()]

    veri = {
        "meta": {"baslangic": t0, "bitis": t1, "utc_fark_sn": -3 * 3600, "pencere_sn": PENCERE,
                 "gun": "Cuma, 7 Temmuz 2017 (CICIDS2017)",
                 "ozellikler": [OZELLIK_ADLARI[o] for o in OZELLIKLER],
                 "yontemler": yontemler, "butceler": BUTCELER, "esikler": esikler,
                 "turler": TURLER},
        "cihazlar": [{"ip": ip, "rol": ROLLER.get(ip, ""), "ic": ic_mi(ip), "gecmis": ip in gecmisli,
                      "dugum": dugum_no.get(dugum_adi(ip) or "", -1)} for ip in cihaz_list],
        "dugumler": [{"ad": d, "rol": ROLLER.get(d, ""), "ic": ic_mi(d)} for d in dugumler],
        "pencereler": {
            "cihaz": [cihaz_no[c] for c in test["cihaz"]],
            "t": (test["pencere"] - t0).astype(int).tolist(),
            "puan": puanlar,
            "etiket": test["saldiri_turu"].map({t: i for i, t in enumerate(TURLER)})
                      .fillna(-1).astype(int).tolist(),
            "oz": np.round(test[OZELLIKLER].to_numpy(dtype=float), 4).tolist(),
        },
        "taban": taban,
        "akislar": akislar,
        "olaylar": olaylar,
        "deney": deney,
    }
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    CIKTI.write_text(json.dumps(veri, ensure_ascii=False, separators=(",", ":")))
    print(f"{len(test)} pencere, {len(cihaz_list)} cihaz, {len(dugumler)} düğüm, "
          f"{len(akislar)} akış satırı -> {CIKTI} ({CIKTI.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
