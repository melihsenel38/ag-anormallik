"""Canlı izleme: Zeek'in canlı conn.log çıktısını izler, pencereleri puanlar ve
Ağ Gözlem uygulamasının okuduğu veri dosyasını (veri.json ile aynı biçim) üretir.

Komutlar (kullanıcı yetkisiyle çalışır; yalnızca Zeek root ister, bkz. lab/izle.sh):
    .venv/bin/python src/canli.py izle            # topla + (model varsa) puanla, sürekli
    .venv/bin/python src/canli.py egit            # biriken normal trafikle modelleri eğit
    .venv/bin/python src/canli.py durum           # öğrenme verisi ve model özeti

Akış:
- conn.log satır satır okunur (dosya yeniden oluşturulursa baştan açılır).
- Zeek bir bağlantıyı ancak kapanınca (veya zaman aşımında) yazar. Bu yüzden bir
  pencere, bitişinden BEKLEME saniye sonra kesinleştirilir; daha geç gelen
  bağlantılar "geç kalan" olarak sayılır ve atılır (sayısı veri dosyasında).
- Model yokken kesinleşen pencereler öğrenme verisine eklenir (data/canli/ogrenme.csv).
- Model varken pencereler üç yöntemle puanlanır; puan, öğrenme verisinin doğrulama
  bölümündeki puanlara göre yüzdeliğe çevrilir (CICIDS deneyindeki gibi).
- Gerçek etiketler (varsa) lab/olaylar.jsonl'den okunur; yalnızca gösterim içindir.
"""
import argparse
import ipaddress
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import OZELLIKLER, pencere_ozellikleri  # noqa: E402
from modeller import CihazBazliIF, OrtakIF, SabitEsik  # noqa: E402
from zeek_conn import SAYISAL  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
CANLI = Path(os.environ.get("AGGOZLEM_CANLI", KOK / "data/canli"))   # test için değiştirilebilir
ZEEK_DIZIN = CANLI / "zeek"           # her dinlenen arayüz için bir alt klasör: zeek/<arayüz>/conn.log
OGRENME = CANLI / "ogrenme.csv"
MODEL = CANLI / "model.joblib"
PUANLAR = CANLI / "puanlar.csv"         # model varken puanlanan her pencere (kalıcı kayıt)
CIKTI = CANLI / "veri.json"
AYAR = KOK / "lab/ag_ayarlari.json"
OLAYLAR = KOK / "lab/olaylar.jsonl"

PENCERE = 30
BEKLEME_VARSAYILAN = 150   # sn: pencere bitişinden sonra geç gelen bağlantılar için pay
                           # (ag_ayarlari.json "bekleme_sn" ile değiştirilebilir)
GOSTER_SAAT = 2.0       # veri dosyasında tutulan geçmiş
YAZ_ARALIK = 2.0        # sn
BUTCELER = [0.005, 0.01, 0.02]
TURLER = ["Tarama", "Ani artış", "Büyük aktarım", "Başarısız bağlantı"]

OZELLIK_ADLARI = {
    "baglanti_sayisi": "Bağlantı sayısı", "farkli_hedef_ip": "Farklı hedef IP",
    "farkli_hedef_port": "Farklı hedef port", "gonderilen_bayt": "Gönderilen bayt",
    "alinan_bayt": "Alınan bayt", "paket_sayisi": "Paket sayısı",
    "sure_ort": "Ort. bağlantı süresi (s)", "sure_medyan": "Medyan bağlantı süresi (s)",
    "sure_maks": "En uzun bağlantı (s)", "tcp_basarisiz_oran": "TCP başarısız oranı",
    "udp_yanitsiz_oran": "UDP yanıtsız oranı", "ara_zaman_ort": "Ort. bağlantı aralığı (s)",
    "ara_zaman_std": "Bağlantı aralığı std (s)",
}


# ---------------------------------------------------------------- ayarlar
def ayarlar():
    varsayilan = {"ic_aglar": ["192.168.64.0/24", "192.168.128.0/24"], "cihazlar": {},
                  "min_pencere": 60}
    if AYAR.exists():
        varsayilan.update(json.loads(AYAR.read_text()))
    varsayilan["_aglar"] = [ipaddress.ip_network(a) for a in varsayilan["ic_aglar"]]
    return varsayilan


def ic_mi(ip, ay):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(a in n for n in ay["_aglar"])


def dugum_adi(ip, ay):
    if ":" in ip:
        return None
    if ip.startswith(("224.", "239.", "255.")) or ip.endswith(".255"):
        return "Yayın / çoklu yayın"
    return ip if ic_mi(ip, ay) else "Dış ağ"


# ---------------------------------------------------------------- conn.log izleyici
class ConnIzleyici:
    """conn.log'u satır satır okur; dosya yeniden oluşturulursa baştan açar."""

    def __init__(self, yol):
        self.yol, self.f, self.ino, self.alanlar, self.artik = yol, None, None, None, ""

    def _ac(self):
        if self.f:
            self.f.close()
        self.f = open(self.yol, "r", errors="replace")
        self.ino, self.alanlar, self.artik = os.fstat(self.f.fileno()).st_ino, None, ""

    def oku(self):
        if not self.yol.exists():
            return []
        if self.f is None or os.stat(self.yol).st_ino != self.ino:
            self._ac()
        veri = self.artik + self.f.read()
        satirlar = veri.split("\n")
        self.artik = satirlar.pop()          # yarım kalan son satır
        kayitlar = []
        for s in satirlar:
            if s.startswith("#fields"):
                self.alanlar = s.split("\t")[1:]
            elif s and not s.startswith("#") and self.alanlar:
                d = dict(zip(self.alanlar, s.split("\t")))
                kayitlar.append(d)
        return kayitlar


def _sayi(x):
    """Boş/NaN değerleri 0 kabul eden sayı dönüşümü."""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if np.isnan(x) else x


def yonetim_mi(k, ay):
    """Mac (gözlemci/yönetim) ile laboratuvar makineleri arasındaki SSH bağlantısı mı?"""
    yonetici = {ip for ip, c in ay["cihazlar"].items() if "gözlemci" in c.get("ad", "").lower()}
    try:
        port = int(float(k.get("id.resp_p")))
    except (TypeError, ValueError):
        return False
    return port == 22 and (k.get("id.orig_h") in yonetici or k.get("id.resp_h") in yonetici)


def tabloya(kayitlar):
    df = pd.DataFrame(kayitlar).replace({"-": np.nan, "(empty)": np.nan})
    for s in SAYISAL:
        if s in df.columns:
            df[s] = pd.to_numeric(df[s], errors="coerce")
    return df


# ---------------------------------------------------------------- model
def egit(min_pencere=None):
    ay = ayarlar()
    if not OGRENME.exists():
        sys.exit("Öğrenme verisi yok: önce 'izle' ile normal trafik toplayın.")
    tablo = pd.read_csv(OGRENME).sort_values("pencere")
    sure_saat = (tablo["pencere"].max() - tablo["pencere"].min() + PENCERE) / 3600
    if len(tablo) < 200:
        sys.exit(f"Öğrenme verisi az: {len(tablo)} pencere ({sure_saat:.2f} saat). "
                 "En az ~200 pencere önerilir.")
    sinir = tablo["pencere"].min() + 0.7 * (tablo["pencere"].max() - tablo["pencere"].min())
    egitim, dogrulama = tablo[tablo["pencere"] < sinir], tablo[tablo["pencere"] >= sinir]
    dogrulama_saat = max((dogrulama["pencere"].max() - dogrulama["pencere"].min() + PENCERE) / 3600, 1e-6)
    mp = min_pencere or ay["min_pencere"]
    modeller, dogrulama_puan = {}, {}
    for m in (SabitEsik(), OrtakIF(0), CihazBazliIF(mp, 0)):
        m.fit(egitim)
        modeller[m.ad] = m
        dogrulama_puan[m.ad] = np.sort(m.puan(dogrulama))
    # Bu eşikte normal trafikte beklenen yanlış alarm/saat (doğrulama verisine göre)
    egri = {}
    for ad, s in dogrulama_puan.items():
        yuzde = 100 * np.searchsorted(s, s, side="right") / len(s)
        egri[ad] = [[p, round(float((yuzde > p).sum() / dogrulama_saat), 2)]
                    for p in (90, 95, 97, 98, 99, 99.5, 99.8, 99.9)]
    profil = {"_genel": _profil(egitim)}
    for ip, alt in egitim.groupby("cihaz"):
        if len(alt) >= 20:
            profil[ip] = _profil(alt)
    gecmisli = sorted(modeller["cihaz_bazli_if"].cihaz_model)
    joblib.dump({"modeller": modeller, "dogrulama": dogrulama_puan, "egri": egri, "profil": profil,
                 "gecmisli": gecmisli, "egitim_pencere": len(egitim), "dogrulama_pencere": len(dogrulama),
                 "ogrenme_saat": sure_saat, "egitim_zamani": time.time(), "min_pencere": mp}, MODEL)
    print(f"Eğitildi: {len(egitim)} eğitim + {len(dogrulama)} doğrulama penceresi "
          f"({sure_saat:.2f} saat). Kendi modeli olan cihazlar ({len(gecmisli)}): {', '.join(gecmisli) or '—'}")
    print("Yüzde 99 eşiğinde beklenen yanlış alarm/saat:",
          {k: dict(map(tuple, v))[99] for k, v in egri.items()})


def _profil(df):
    return {"medyan": [round(float(x), 4) for x in df[OZELLIKLER].median()],
            "p99": [round(float(x), 4) for x in df[OZELLIKLER].quantile(0.99)]}


# ---------------------------------------------------------------- izleme döngüsü
class Izleyici:
    def __init__(self):
        self.ay = ayarlar()
        self.bekleme = int(self.ay.get("bekleme_sn", BEKLEME_VARSAYILAN))
        self.izleyiciler = {}                # conn.log yolu -> ConnIzleyici
        self.gorulen = {}                    # bağlantı beşlisi -> görülen başlangıç zamanları
        self.yonetim_atlanan = 0
        self.bekleyen = defaultdict(list)    # pencere başlangıcı -> bağlantı kayıtları
        self.kesin = []                      # kesinleşmiş pencere satırları (dict)
        self.akis = defaultdict(lambda: [0, 0.0, -1])   # (dk, a, b) -> [n, bayt, tur]
        self.gec_kalan = 0
        self.son_kesin = -1                  # kesinleşen son pencere başlangıcı
        self.gecikmeler = []                 # bağlantı kapanışı → okunma gecikmesi (sn)
        self.son_ts = None
        self.model = None
        self.model_mtime = None
        self.baslangic = time.time()

    def model_yukle(self):
        if not MODEL.exists():
            if self.model is not None:
                print("Model kaldırıldı: öğrenme moduna dönüldü", flush=True)
            self.model, self.model_mtime = None, None
            return
        if MODEL.stat().st_mtime != self.model_mtime:
            self.model = joblib.load(MODEL)
            self.model_mtime = MODEL.stat().st_mtime
            print(f"Model yüklendi ({len(self.model['gecmisli'])} cihaz kendi modeliyle)", flush=True)

    def olaylar(self):
        if not OLAYLAR.exists():
            return []
        o = []
        for s in OLAYLAR.read_text().splitlines():
            try:
                o.append(json.loads(s))
            except json.JSONDecodeError:
                pass
        return o

    def adim(self):
        simdi = time.time()
        kayitlar = []
        for yol in sorted(ZEEK_DIZIN.glob("*/conn.log")):
            if yol.parent.name == "eski":
                continue
            iz = self.izleyiciler.setdefault(yol, ConnIzleyici(yol))
            kayitlar += iz.oku()
        kayitlar = self.tekille(kayitlar, simdi)
        if kayitlar:
            df = tabloya(kayitlar)
            df = df[df["ts"].notna()]
            kapanis = df["ts"] + df["duration"].fillna(0)
            self.gecikmeler += list(np.clip(simdi - kapanis, 0, None))[-500:]
            self.gecikmeler = self.gecikmeler[-2000:]
            for k in df.to_dict("records"):
                w = int(k["ts"] // PENCERE * PENCERE)
                if w <= self.son_kesin:
                    self.gec_kalan += 1
                else:
                    self.bekleyen[w].append(k)
                a, b = dugum_adi(str(k["id.orig_h"]), self.ay), dugum_adi(str(k["id.resp_h"]), self.ay)
                if a and b:
                    e = self.akis[(int(k["ts"] // 60), a, b)]
                    e[0] += 1
                    e[1] += _sayi(k.get("orig_bytes")) + _sayi(k.get("resp_bytes"))
            self.son_ts = max(self.son_ts or 0, float(df["ts"].max()))
        # bekleme süresi dolan pencereleri kesinleştir
        hazir = sorted(w for w in self.bekleyen if w + PENCERE + self.bekleme <= simdi)
        if hazir:
            kayit = [k for w in hazir for k in self.bekleyen.pop(w)]
            tablo = pencere_ozellikleri(tabloya(kayit), PENCERE)
            tablo = tablo[tablo["pencere"].isin(hazir)]
            self.son_kesin = max(hazir)
            self.pencereleri_isle(tablo)
        self.budama(simdi)

    def tekille(self, kayitlar, simdi):
        """Aynı bağlantı birden çok arayüzde görülürse (ör. istemci→sunucu hem istemcinin
        hem sunucunun vmenet arayüzünde) bir kez say: aynı beşli + başlangıç zamanı farkı < 1 sn.
        Ayrıca Mac ile laboratuvar makineleri arasındaki SSH (port 22) yönetim trafiği
        dışarıda bırakılır: senaryoları başlatmak içindir, ağın davranışı değildir."""
        tek = []
        for k in kayitlar:
            if yonetim_mi(k, self.ay):
                self.yonetim_atlanan += 1
                continue
            besli = (k.get("id.orig_h"), k.get("id.orig_p"), k.get("id.resp_h"), k.get("id.resp_p"),
                     k.get("proto"))
            ts = _sayi(k.get("ts"))
            onceki = self.gorulen.setdefault(besli, [])
            if any(abs(ts - t) < 1.0 for t in onceki):
                continue
            onceki.append(ts)
            tek.append(k)
        if len(self.gorulen) > 50000:
            self.gorulen = {b: [t for t in ts if t > simdi - 900] for b, ts in self.gorulen.items()}
            self.gorulen = {b: ts for b, ts in self.gorulen.items() if ts}
        return tek

    def pencereleri_isle(self, tablo):
        if tablo.empty:
            return
        if self.model is None:
            yeni = not OGRENME.exists()
            tablo.to_csv(OGRENME, mode="a", header=yeni, index=False)
        satirlar = tablo.to_dict("records")
        if self.model is not None:
            for ad, m in self.model["modeller"].items():
                ham = m.puan(tablo)
                d = self.model["dogrulama"][ad]
                yuzde = 100 * np.searchsorted(d, ham, side="right") / len(d)
                for s, y in zip(satirlar, yuzde):
                    s[f"p_{ad}"] = round(float(y), 2)
            pd.DataFrame(satirlar).to_csv(PUANLAR, mode="a", header=not PUANLAR.exists(), index=False)
        self.kesin += satirlar

    def budama(self, simdi):
        sinir = simdi - GOSTER_SAAT * 3600
        self.kesin = [s for s in self.kesin if s["pencere"] >= sinir]
        for k in [k for k in self.akis if k[0] * 60 < sinir]:
            del self.akis[k]

    # ---------------------------------------------------------- veri dosyası
    def yaz(self):
        simdi = time.time()
        ay, model = self.ay, self.model
        kesin = self.kesin
        t0 = int((min([s["pencere"] for s in kesin] + [k[0] * 60 for k in self.akis] + [simdi - 600]))
                 // 60 * 60)
        # gerçek etiketler (trafik üretecinin bağımsız günlüğü)
        olaylar = [o for o in self.olaylar() if o.get("son", simdi) >= t0]

        def etiket(ip, w):
            for o in olaylar:
                if ip in o.get("cihazlar", []) and o["bas"] - PENCERE < w <= o.get("son", simdi) + PENCERE:
                    return TURLER.index(o["tur"]) if o["tur"] in TURLER else 0
            return -1

        ipler = sorted({s["cihaz"] for s in kesin} | {ip for ip in ay["cihazlar"]},
                       key=lambda ip: (not ic_mi(ip, ay), ":" in ip, ip))
        dugum_list = sorted({d for k in self.akis for d in k[1:]} |
                            {dugum_adi(ip, ay) for ip in ipler if dugum_adi(ip, ay)},
                            key=lambda d: (not d[0].isdigit(), d))
        dno = {d: i for i, d in enumerate(dugum_list)}
        cno = {ip: i for i, ip in enumerate(ipler)}
        ad = lambda ip: ay["cihazlar"].get(ip, {})  # noqa: E731

        yontemler = ["sabit_esik", "ortak_if", "cihaz_bazli_if"]
        puan = {y: [s.get(f"p_{y}", 0.0) for s in kesin] for y in yontemler}
        gec = self.gecikmeler
        veri = {
            "meta": {
                "baslangic": t0, "bitis": int(simdi), "utc_fark_sn": -time.timezone + 3600 * time.localtime().tm_isdst,
                "pencere_sn": PENCERE, "gun": "Canlı · " + time.strftime("%d.%m.%Y"),
                "ozellikler": [OZELLIK_ADLARI[o] for o in OZELLIKLER], "yontemler": yontemler,
                "butceler": BUTCELER, "esikler": {y: [99.5, 99.0, 98.0] for y in yontemler},
                "turler": TURLER, "kaynak": "canli",
                "canli": {
                    "model": model is not None,
                    "ogrenme_pencere": int(sum(1 for _ in open(OGRENME)) - 1) if OGRENME.exists() else 0,
                    "egitim_pencere": model["egitim_pencere"] if model else 0,
                    "kendi_modeli_olan": model["gecmisli"] if model else [],
                    "yanlis_alarm_egrisi": model["egri"] if model else {},
                    "bekleme_sn": self.bekleme, "gec_kalan": self.gec_kalan,
                    "yonetim_atlanan": self.yonetim_atlanan,
                    "gecikme_medyan_sn": round(float(np.median(gec)), 1) if gec else None,
                    "son_baglanti": self.son_ts,
                    "conn_log_var": any(p.parent.name != "eski" for p in ZEEK_DIZIN.glob("*/conn.log")),
                    "arayuzler": sorted(str(p.parent.name) for p in self.izleyiciler),
                },
            },
            "cihazlar": [{"ip": ip, "rol": ad(ip).get("rol", ""), "ad": ad(ip).get("ad") or None,
                          "ic": ic_mi(ip, ay), "gecmis": bool(model and ip in model["gecmisli"]),
                          "dugum": dno.get(dugum_adi(ip, ay) or "", -1)} for ip in ipler],
            "dugumler": [{"ad": d, "rol": ad(d).get("ad") or ad(d).get("rol", ""), "ic": ic_mi(d, ay)}
                         for d in dugum_list],
            "pencereler": {
                "cihaz": [cno[s["cihaz"]] for s in kesin],
                "t": [int(s["pencere"] - t0) for s in kesin],
                "puan": puan,
                "etiket": [etiket(s["cihaz"], s["pencere"]) for s in kesin],
                "oz": [[round(float(s[o]), 4) for o in OZELLIKLER] for s in kesin],
            },
            "taban": model["profil"] if model else {},
            "akislar": sorted([[k[0] - t0 // 60, dno[k[1]], dno[k[2]], v[0], int(v[1]), v[2]]
                               for k, v in self.akis.items() if k[0] * 60 >= t0]),
            "olaylar": [{"tur": o["tur"], "bas": int(o["bas"] - t0), "son": int(o.get("son", simdi) - t0),
                         "cihazlar": o.get("cihazlar", [])} for o in olaylar],
            "deney": {},
        }
        gecici = CIKTI.with_suffix(".tmp")
        gecici.write_text(json.dumps(veri, ensure_ascii=False, separators=(",", ":")))
        os.replace(gecici, CIKTI)          # atomik: uygulama yarım dosya görmez


def izle():
    CANLI.mkdir(parents=True, exist_ok=True)
    iz = Izleyici()
    print(f"İzleniyor: {ZEEK_DIZIN}/*/conn.log\nVeri dosyası: {CIKTI}", flush=True)
    son_yaz = 0.0
    while True:
        iz.model_yukle()
        iz.adim()
        if time.time() - son_yaz >= YAZ_ARALIK:
            iz.yaz()
            son_yaz = time.time()
        time.sleep(0.5)


def durum():
    n = sum(1 for _ in open(OGRENME)) - 1 if OGRENME.exists() else 0
    print(f"Öğrenme verisi: {n} pencere")
    if MODEL.exists():
        m = joblib.load(MODEL)
        print(f"Model: {m['egitim_pencere']} eğitim / {m['dogrulama_pencere']} doğrulama penceresi, "
              f"{m['ogrenme_saat']:.2f} saat; kendi modeli olan: {m['gecmisli']}")
    else:
        print("Model: yok (öğrenme modu)")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("komut", choices=["izle", "egit", "durum"])
    p.add_argument("--min-pencere", type=int)
    a = p.parse_args()
    {"izle": izle, "egit": lambda: egit(a.min_pencere), "durum": durum}[a.komut]()
