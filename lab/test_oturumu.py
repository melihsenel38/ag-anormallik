"""Canlı laboratuvar test oturumu: öğren → eğit → senaryolu test → değerlendir → kaydet.

    .venv/bin/python lab/test_oturumu.py                     # varsayılanlar (≈ 2,5 saat)
    .venv/bin/python lab/test_oturumu.py --ogrenme-dk 90 --tur 2 --tohum 7

Ön koşullar (betik kontrol eder):
  - lab-sunucu ve lab-istemci çalışıyor, normal trafik akıyor
  - Zeek dinliyor: sudo ./lab/izle.sh  (kayit.pcap ile)
  - başka bir 'canli.py izle' süreci çalışmıyor (toplayıcıyı bu betik başlatır)

KURALLAR (test başlamadan sabitlenir; test sonuçlarına bakılarak hiçbir ayar değiştirilmez):
  - Öğrenme döneminde hiçbir senaryo çalışmaz.
  - Olay eşleştirme: bir olay, kaynak cihazın (lab-istemci) [başlangıç-30 sn, bitiş+30 sn]
    aralığıyla kesişen pencerelerinden en az birinde alarm varsa "yakalandı" sayılır.
  - Bu aralık dışındaki her alarm penceresi yanlış alarmdır (hangi cihazda olursa olsun).
  - Eşikler sabit: doğrulama yüzdeliği 99,5 / 99 / 98.
  - Mac ↔ laboratuvar SSH (port 22) yönetim trafiği değerlendirme dışıdır (src/canli.py).
"""
import argparse
import json
import platform
import random
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))
sys.path.insert(0, str(KOK / "lab"))
import canli  # noqa: E402
from degerlendirme import metrikler  # noqa: E402

PY = str(KOK / ".venv/bin/python")
ESIKLER = [99.5, 99.0, 98.0]
YONTEMLER = ["sabit_esik", "ortak_if", "cihaz_bazli_if"]


def log(m):
    print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)


def bekle(sn, neden=""):
    if neden:
        log(f"{neden} ({sn / 60:.1f} dk)")
    time.sleep(sn)


class Oturum:
    def __init__(self, a):
        self.a = a
        self.dizin = KOK / "experiments" / f"lab_{datetime.now():%Y%m%d_%H%M%S}"
        self.dizin.mkdir(parents=True)
        self.ekran = self.dizin / "ekran"
        self.ekran.mkdir()
        self.toplayici = None
        self.ekran_sureci = None
        self.ayar = canli.ayarlar()
        self.ad = {ip: c["ad"] for ip, c in self.ayar["cihazlar"].items()}
        self.ip = {c["ad"]: ip for ip, c in self.ayar["cihazlar"].items()}
        self.zaman = {}

    # ------------------------------------------------------------ hazırlık
    def on_kontrol(self):
        dosyalar = [p for p in canli.ZEEK_DIZIN.glob("*/conn.log")]
        if not dosyalar:
            sys.exit("Zeek dinlemiyor: önce  sudo ./lab/izle.sh")
        yas = min(time.time() - p.stat().st_mtime for p in dosyalar)
        if yas > 300:
            sys.exit(f"conn.log {yas:.0f} sn'dir güncellenmiyor: Zeek çalışıyor mu?")
        if not list(canli.ZEEK_DIZIN.glob("*/kayit.pcap")):
            sys.exit("Ham paket kaydı (kayit.pcap) yok: Zeek'i güncel  sudo ./lab/izle.sh  ile yeniden başlatın.")
        r = subprocess.run(["pgrep", "-f", "canli.py izle"], capture_output=True, text=True)
        if r.stdout.strip():
            sys.exit("Başka bir 'canli.py izle' çalışıyor; durdurun (bu betik kendi toplayıcısını başlatır).")
        log(f"Ön kontrol tamam: {len(dosyalar)} arayüz, son kayıt {yas:.0f} sn önce")

    def temizle(self):
        yedek = self.dizin / "onceki"
        yedek.mkdir()
        for p in [canli.OGRENME, canli.MODEL, canli.PUANLAR, canli.OLAYLAR]:
            if p.exists():
                shutil.move(str(p), yedek / p.name)
        log("Önceki öğrenme verisi, model, puanlar ve olay günlüğü yedeklenip temizlendi")

    def toplayici_baslat(self):
        self.toplayici = subprocess.Popen([PY, str(KOK / "src/canli.py"), "izle"],
                                          stdout=open(self.dizin / "toplayici.log", "w"),
                                          stderr=subprocess.STDOUT)
        log(f"Toplayıcı başladı (pid {self.toplayici.pid})")

    def ekran_baslat(self):
        """Uygulama penceresinin 30 sn'de bir ekran görüntüsü (hızlandırılmış video için)."""
        kod = self.dizin / "pencere.swift"
        kod.write_text('import CoreGraphics\n'
                       'let l = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as! [[String: Any]]\n'
                       'for w in l where (w[kCGWindowLayer as String] as? Int) == 0 && '
                       '(w[kCGWindowOwnerName as String] as? String) == "Ağ Gözlem" { print(w[kCGWindowNumber as String]!); break }\n')
        ikili = self.dizin / "pencere"
        subprocess.run(["swiftc", "-O", str(kod), "-o", str(ikili)], capture_output=True)
        betik = self.dizin / "ekran.sh"
        betik.write_text(f'''#!/bin/bash
i=0
while true; do
  W=$("{ikili}" 2>/dev/null)
  [ -n "$W" ] && screencapture -x -o -l$W "{self.ekran}/$(printf %05d $i).png" && i=$((i+1))
  sleep 30
done
''')
        betik.chmod(0o755)
        self.ekran_sureci = subprocess.Popen([str(betik)])

    # ------------------------------------------------------------ aşamalar
    def ogren(self):
        self.zaman["ogrenme_bas"] = time.time()
        sure = self.a.ogrenme_dk * 60
        bitis = time.time() + sure
        while time.time() < bitis:
            time.sleep(min(300, max(bitis - time.time(), 1)))
            log(f"Öğrenme: {self.pencere_sayilari()}")
        for uzatma in range(3):
            cikti = subprocess.run([PY, str(KOK / "src/canli.py"), "egit"], capture_output=True, text=True)
            (self.dizin / f"egit_{uzatma}.txt").write_text(cikti.stdout + cikti.stderr)
            log(cikti.stdout.strip().splitlines()[0] if cikti.stdout.strip() else cikti.stderr.strip())
            m = __import__("joblib").load(canli.MODEL) if canli.MODEL.exists() else None
            eksik = [ad for ad in ("lab-istemci", "lab-sunucu", "Mac (gözlemci)")
                     if not m or self.ip[ad] not in m["gecmisli"]]
            if not eksik:
                break
            if uzatma == 2:
                log(f"UYARI: şu cihazların kendi modeli yok, ortak modelle puanlanacak: {eksik}")
                break
            # model, öğrenme verisi toplanmaya devam etsin diye kaldırılır
            canli.MODEL.unlink(missing_ok=True)
            bekle(20 * 60, f"Kendi modeli olmayan cihazlar var ({eksik}); öğrenme uzatılıyor")
        self.zaman["egitim"] = time.time()
        bekle(30, "Toplayıcının modeli yüklemesi bekleniyor")

    def pencere_sayilari(self):
        if not canli.OGRENME.exists():
            return "henüz pencere yok"
        t = pd.read_csv(canli.OGRENME)
        return ", ".join(f"{self.ad.get(ip, ip)}={n}" for ip, n in t["cihaz"].value_counts().items())

    def test(self):
        import senaryo
        rng = random.Random(self.a.tohum)
        plan = []
        for tur in range(self.a.tur):
            sira = list(senaryo.SENARYOLAR)
            rng.shuffle(sira)
            plan += [(tur + 1, ad, rng.randint(self.a.ara_min, self.a.ara_max)) for ad in sira]
        (self.dizin / "plan.json").write_text(json.dumps(
            [{"tur": t, "senaryo": s, "sonraki_ara_sn": g} for t, s, g in plan], ensure_ascii=False, indent=1))
        self.zaman["test_bas"] = time.time()
        bekle(self.a.ara_min, "Test başlıyor: önce normal trafik")
        for i, (tur, ad, ara) in enumerate(plan):
            log(f"Senaryo {i + 1}/{len(plan)} (tur {tur}): {ad}")
            senaryo.calistir(ad)
            if i < len(plan) - 1:
                bekle(ara, "Normal trafik")
        bekle(self.a.son_bekleme, "Son pencerelerin kesinleşmesi bekleniyor")
        self.zaman["test_son"] = time.time()

    # ------------------------------------------------------------ kayıt ve değerlendirme
    def durdur(self):
        for p in (self.toplayici, self.ekran_sureci):
            if p and p.poll() is None:
                p.send_signal(signal.SIGTERM)
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()

    def kaydet(self):
        h = self.dizin / "veri"
        h.mkdir(exist_ok=True)
        for p in canli.ZEEK_DIZIN.glob("*/conn.log"):
            shutil.copy2(p, h / f"{p.parent.name}_conn.log")
        for p in canli.ZEEK_DIZIN.glob("*/kayit.pcap"):
            shutil.copy2(p, h / f"{p.parent.name}_kayit.pcap")
        for p in [canli.OGRENME, canli.MODEL, canli.PUANLAR, canli.OLAYLAR, canli.CIKTI, canli.AYAR]:
            if p.exists():
                shutil.copy2(p, h / p.name)
        surumler = {"python": platform.python_version(), "platform": platform.platform()}
        for paket in ("sklearn", "pandas", "numpy"):
            surumler[paket] = __import__(paket).__version__
        surumler["zeek"] = subprocess.run(["zeek", "--version"], capture_output=True, text=True).stdout.strip()
        (self.dizin / "oturum.json").write_text(json.dumps({
            "argumanlar": vars(self.a), "zaman": self.zaman, "surumler": surumler,
            "esikler": ESIKLER, "olay_eslestirme": "kaynak cihazın [bas-30 sn, son+30 sn] ile kesişen pencereleri",
            "bekleme_sn": self.ayar.get("bekleme_sn", canli.BEKLEME_VARSAYILAN),
            "min_pencere": self.ayar.get("min_pencere"),
        }, ensure_ascii=False, indent=1))
        log(f"Ham veriler kaydedildi: {h}")

    def degerlendir(self):
        p = pd.read_csv(canli.PUANLAR)
        p = p[(p["pencere"] >= self.zaman["test_bas"]) & (p["pencere"] < self.zaman["test_son"])].copy()
        olaylar = [json.loads(s) for s in canli.OLAYLAR.read_text().splitlines() if s.strip()]
        p["saldiri"], p["saldiri_turu"], p["olay"] = False, None, None
        for i, o in enumerate(olaylar):
            m = (p["cihaz"].isin(o["cihazlar"]) & (p["pencere"] + canli.PENCERE > o["bas"] - 30)
                 & (p["pencere"] < o["son"] + 30))
            p.loc[m, ["saldiri", "saldiri_turu", "olay"]] = [True, o["tur"], f"{i + 1}_{o['senaryo']}"]
        sure_saat = (self.zaman["test_son"] - self.zaman["test_bas"]) / 3600
        p = p.reset_index(drop=True)
        sonuc = []
        for y in YONTEMLER:
            for e in ESIKLER:
                m = metrikler(p, p[f"p_{y}"].to_numpy(), e, sure_saat)
                olay_yakalama = {}
                for o, alt in p[p["olay"].notna()].groupby("olay"):
                    olay_yakalama[o] = bool((alt[f"p_{y}"] > e).any())
                sonuc.append({"yontem": y, "esik": e, **{k: (None if isinstance(v, float) and np.isnan(v) else v)
                                                          for k, v in m.items()},
                              "olaylar": olay_yakalama})
        (self.dizin / "sonuclar.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1, default=float))
        self.grafik(p, olaylar)
        self.rapor(p, olaylar, sonuc, sure_saat)

    def grafik(self, p, olaylar):
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        renk = {"sabit_esik": "#8c8c8c", "ortak_if": "#4c78a8", "cihaz_bazli_if": "#e45756"}
        cihazlar = sorted(p["cihaz"].unique(), key=lambda ip: self.ad.get(ip, ip))
        fig, eks = plt.subplots(len(cihazlar), 1, figsize=(13, 2.6 * len(cihazlar)), sharex=True, squeeze=False)
        t0 = self.zaman["test_bas"]
        for ax, ip in zip(eks[:, 0], cihazlar):
            alt = p[p["cihaz"] == ip]
            for o in olaylar:
                if ip in o["cihazlar"]:
                    ax.axvspan((o["bas"] - t0) / 60, (o["son"] - t0) / 60, color="#f58518", alpha=0.18)
                    ax.text((o["bas"] - t0) / 60, 100.6, o["tur"], fontsize=7, va="bottom")
            for y in YONTEMLER:
                ax.plot((alt["pencere"] - t0) / 60, alt[f"p_{y}"], ".", ms=3, color=renk[y], label=y)
            ax.axhline(99, color="k", lw=0.6, ls="--")
            ax.set_ylim(80, 101.5)
            ax.set_ylabel(self.ad.get(ip, ip), fontsize=9)
        eks[0, 0].legend(fontsize=7, loc="lower left", ncol=3)
        eks[-1, 0].set_xlabel("Test başından beri dakika")
        fig.suptitle("Test penceresi puanları (doğrulama yüzdeliği); turuncu: senaryo, kesikli: eşik %99")
        fig.tight_layout()
        fig.savefig(self.dizin / "zaman_cizelgesi.png", dpi=130)

    def rapor(self, p, olaylar, sonuc, sure_saat):
        ad = {"sabit_esik": "Sabit eşik", "ortak_if": "Ortak IF", "cihaz_bazli_if": "Cihaz bazlı IF"}
        m = __import__("joblib").load(canli.MODEL)
        s = [f"# Canlı laboratuvar testi — {datetime.fromtimestamp(self.zaman['test_bas']):%d.%m.%Y %H:%M}", "",
             f"- Öğrenme: {self.a.ogrenme_dk} dk normal trafik → {m['egitim_pencere']} eğitim + "
             f"{m['dogrulama_pencere']} doğrulama penceresi",
             f"- Kendi modeli olan cihazlar: {', '.join(self.ad.get(i, i) for i in m['gecmisli']) or 'yok'}",
             f"- Test: {sure_saat * 60:.0f} dk, {len(olaylar)} senaryo ({self.a.tur} tur, tohum {self.a.tohum}); "
             f"{len(p)} pencere, bunların {int(p['saldiri'].sum())} tanesi senaryo aralığında",
             f"- Pencere bekleme payı: {self.ayar.get('bekleme_sn', canli.BEKLEME_VARSAYILAN)} sn "
             "(alarm, pencere bitişinden bu kadar sonra görünür)", "",
             "## Senaryolar", "", "| # | Senaryo | Başlangıç | Süre |", "|---|---|---|---|"]
        for i, o in enumerate(olaylar):
            s.append(f"| {i + 1} | {o['tur']} | {datetime.fromtimestamp(o['bas']):%H:%M:%S} | {o['son'] - o['bas']:.0f} sn |")
        for e in ESIKLER:
            s += ["", f"## Eşik %{e}".replace(".", ","), "",
                  "| Yöntem | Yakalanan olay | Yanlış alarm/saat | Alarm kesinliği | Medyan gecikme (pencere) |",
                  "|---|---|---|---|---|"]
            for r in [r for r in sonuc if r["esik"] == e]:
                yak = sum(r["olaylar"].values())
                g = r.get("gecikme_medyan_sn")
                s.append(f"| {ad[r['yontem']]} | {yak}/{len(r['olaylar'])} | {r['yanlis_alarm_saat_basi']:.1f} | "
                         f"{r['alarm_precision']:.2f} | {'-' if g is None else f'{g:.0f} sn'} |")
        s += ["", "## Olay bazında (eşik %99)", "", "| Olay | " + " | ".join(ad[y] for y in YONTEMLER) + " |",
              "|---|---|---|---|"]
        e99 = {r["yontem"]: r["olaylar"] for r in sonuc if r["esik"] == 99.0}
        for o in e99[YONTEMLER[0]]:
            s.append(f"| {o} | " + " | ".join("✓" if e99[y][o] else "✗" for y in YONTEMLER) + " |")
        s += ["", "![Zaman çizelgesi](zaman_cizelgesi.png)", "",
              "Ham veriler `veri/` klasöründe: conn.log ve kayit.pcap (her arayüz), olay günlüğü, öğrenme "
              "verisi, model, puanlanmış pencereler. `ekran_videosu.mp4`: uygulamanın hızlandırılmış kaydı.", "",
              "Sınırlar: tek oturum, az sayıda cihaz ve olay; sentetik kullanıcı davranışı gerçek ağ çeşitliliğini "
              "temsil etmez. Sonuçlar ön bulgudur."]
        (self.dizin / "rapor.md").write_text("\n".join(s) + "\n")
        log(f"Rapor: {self.dizin / 'rapor.md'}")

    def video(self):
        kareler = sorted(self.ekran.glob("*.png"))
        if len(kareler) < 2:
            return
        import imageio_ffmpeg
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-framerate", "6",
                        "-i", str(self.ekran / "%05d.png"), "-vf", "scale=1600:-2,format=yuv420p",
                        "-c:v", "libx264", "-crf", "22", str(self.dizin / "ekran_videosu.mp4")], check=False)
        log(f"Hızlandırılmış video: {len(kareler)} kare")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--ogrenme-dk", type=int, default=90)
    p.add_argument("--tur", type=int, default=2)
    p.add_argument("--tohum", type=int, default=int(time.time()) % 10000)
    p.add_argument("--ara-min", type=int, default=270, help="senaryolar arası en kısa normal trafik (sn)")
    p.add_argument("--ara-max", type=int, default=420)
    p.add_argument("--son-bekleme", type=int, default=360)
    a = p.parse_args()

    o = Oturum(a)
    log(f"Oturum klasörü: {o.dizin}  (tohum {a.tohum})")
    o.on_kontrol()
    kafein = subprocess.Popen(["caffeinate", "-dimsu", "-w", str(__import__("os").getpid())])
    try:
        o.temizle()
        o.toplayici_baslat()
        o.ekran_baslat()
        o.ogren()
        o.test()
    finally:
        o.durdur()
        o.kaydet()
        kafein.terminate()
    o.degerlendir()
    o.video()
    log("Oturum tamamlandı.")


if __name__ == "__main__":
    main()
