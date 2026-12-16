#!/bin/sh
# lab-istemci üzerinde sürekli çalışan "normal kullanıcı" trafiği.
# Yalnızca laboratuvar sunucusunu hedefler. Ritim rastgeledir ama sınırlıdır:
#   - sayfa ziyaretleri (2–20 sn arayla, bazen art arda birkaç sayfa)
#   - ara sıra dosya indirme (16 KB – 1 MB)
#   - seyrek, hızı sınırlı kısa iperf3 aktarımı (yedekleme benzeri, ≤ 2 MB/s, 5 sn)
#   - her ~30 sn'de bir ping
SUNUCU="${1:-$(cat /etc/lab_sunucu 2>/dev/null)}"
[ -n "$SUNUCU" ] || { echo "sunucu adresi yok"; exit 1; }
W="http://$SUNUCU:8080"
son_ping=0

while true; do
    r=$((RANDOM % 100))
    if [ $r -lt 70 ]; then
        n=$((1 + RANDOM % 3))                       # 1–3 sayfa art arda
        for _ in $(seq 1 $n); do
            wget -q -O /dev/null "$W/sayfa$((1 + RANDOM % 30)).html"
            sleep "0.$((RANDOM % 9 + 1))"
        done
    elif [ $r -lt 95 ]; then
        set -- 16 64 256 1024
        shift $((RANDOM % 4)); boyut=$1
        wget -q -O /dev/null "$W/dosya_${boyut}k.bin"
    else
        iperf3 -c "$SUNUCU" -t 5 -b 2M >/dev/null 2>&1
    fi
    simdi=$(date +%s)
    if [ $((simdi - son_ping)) -ge 30 ]; then
        ping -c 2 -q "$SUNUCU" >/dev/null 2>&1
        son_ping=$simdi
    fi
    sleep $((2 + RANDOM % 18))
done
