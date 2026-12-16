"""Kontrollü sapma senaryoları (yalnızca kendi izole laboratuvarımızda).

Her senaryo lab-istemci üzerinde çalıştırılır, YALNIZCA lab-sunucu'yu hedefler;
süre, hız ve hacim sınırlıdır. Başlangıç/bitiş zamanı bağımsız olay günlüğüne
(lab/olaylar.jsonl) yazılır: uygulama bunu "gerçek etiket" olarak gösterir, modele
hiçbir zaman verilmez.

    .venv/bin/python lab/senaryo.py tarama          # 1–300 arası portlara sınırlı bağlantı denemesi
    .venv/bin/python lab/senaryo.py ani_artis       # 30 sn boyunca sık web isteği
    .venv/bin/python lab/senaryo.py buyuk_aktarim   # 30 sn, 40 Mbit/s iperf3 yükleme
    .venv/bin/python lab/senaryo.py basarisiz       # kapalı porta 40 sn tekrarlı bağlantı
    .venv/bin/python lab/senaryo.py hepsi           # hepsi, aralarında 3 dk normal trafik

Not: Öğrenme modundayken senaryo çalıştırmayın; model sapmayı normal diye öğrenir.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
AYAR = json.loads((KOK / "lab/ag_ayarlari.json").read_text())
OLAYLAR = KOK / "lab/olaylar.jsonl"
ANAHTAR = KOK / "lab/anahtar/lab_ed25519"
ad_ip = {c["ad"]: ip for ip, c in AYAR["cihazlar"].items()}
ISTEMCI, SUNUCU = ad_ip["lab-istemci"], ad_ip["lab-sunucu"]

# Her senaryo: (olay türü, istemcide çalışacak komut, açıklama)
SENARYOLAR = {
    "tarama": ("Tarama", f"""python3 - <<'PY'
import socket, time
for p in range(1, 301):
    s = socket.socket(); s.settimeout(0.2)
    try: s.connect(("{SUNUCU}", p))
    except Exception: pass
    s.close(); time.sleep(0.1)          # ~10 port/sn, toplam ~30 sn
PY""", "1–300 arası portlara ~10 port/sn bağlantı denemesi"),
    "ani_artis": ("Ani artış", f"""end=$(( $(date +%s) + 30 ))
while [ $(date +%s) -lt $end ]; do
  wget -q -O /dev/null http://{SUNUCU}:8080/sayfa$((RANDOM % 30 + 1)).html; sleep 0.05
done""", "30 sn boyunca saniyede ~10 web isteği"),
    "buyuk_aktarim": ("Büyük aktarım", f"iperf3 -c {SUNUCU} -t 30 -b 40M >/dev/null",
                      "30 sn, 40 Mbit/s yükleme (~150 MB, deneme verisi)"),
    "basarisiz": ("Başarısız bağlantı", f"""python3 - <<'PY'
import socket, time
end = time.time() + 40
while time.time() < end:
    s = socket.socket(); s.settimeout(0.3)
    try: s.connect(("{SUNUCU}", 9999))
    except Exception: pass
    s.close(); time.sleep(0.2)          # kapalı porta ~5 deneme/sn
PY""", "kapalı porta (9999) 40 sn boyunca ~5 deneme/sn"),
}


def calistir(ad):
    tur, komut, aciklama = SENARYOLAR[ad]
    print(f"▶ {tur}: {aciklama}  ({ISTEMCI} → {SUNUCU})", flush=True)
    bas = time.time()
    subprocess.run(["ssh", "-i", str(ANAHTAR), "-o", f"UserKnownHostsFile={KOK}/lab/anahtar/known_hosts",
                    "-o", "BatchMode=yes", f"alpine@{ISTEMCI}", komut], check=False)
    son = time.time()
    with OLAYLAR.open("a") as f:
        f.write(json.dumps({"tur": tur, "bas": round(bas, 1), "son": round(son, 1),
                            "cihazlar": [ISTEMCI], "hedef": SUNUCU, "senaryo": ad},
                           ensure_ascii=False) + "\n")
    print(f"■ bitti ({son - bas:.0f} sn) → {OLAYLAR.name}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in [*SENARYOLAR, "hepsi"]:
        sys.exit(__doc__)
    if sys.argv[1] == "hepsi":
        for i, ad in enumerate(SENARYOLAR):
            if i:
                print("… 3 dk normal trafik", flush=True)
                time.sleep(180)
            calistir(ad)
    else:
        calistir(sys.argv[1])
