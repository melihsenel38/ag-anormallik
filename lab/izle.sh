#!/bin/bash
# Laboratuvar ağını Zeek ile canlı dinler (ağ arayüzünü okumak root yetkisi ister):
#   sudo ./lab/izle.sh            # arayüzü kendisi bulur (UTM'nin sanal köprüsü)
#   sudo ./lab/izle.sh bridge101  # belirli bir arayüz
#
# Yalnızca Zeek root olarak çalışır; puanlama ve uygulama kullanıcı yetkisiyle çalışır:
#   .venv/bin/python src/canli.py izle
#
# Canlı izleme için zaman aşımları kısaltılmıştır: Zeek bir bağlantıyı ancak kapanınca
# (veya bu süre boyunca sessiz kalınca) conn.log'a yazar.
set -euo pipefail
KOK="$(cd "$(dirname "$0")/.." && pwd)"
HEDEF="$KOK/data/canli/zeek"

if [ "$(id -u)" -ne 0 ]; then
    echo "Bu betik sudo ile çalıştırılmalı: sudo $0 $*"; exit 1
fi

ARAYUZ="${1:-}"
if [ -z "$ARAYUZ" ]; then
    for a in $(ifconfig -l); do
        case "$a" in bridge1*) ;; *) continue ;; esac
        if ifconfig "$a" | grep -qE "inet 192\.168\.(64|128)\."; then ARAYUZ="$a"; break; fi
    done
fi
[ -n "$ARAYUZ" ] || { echo "UTM sanal ağ köprüsü bulunamadı: laboratuvar makineleri çalışıyor mu?"; exit 1; }

ZEEK="$(command -v zeek || echo /opt/homebrew/bin/zeek)"
mkdir -p "$HEDEF"
cd "$HEDEF"
# önceki oturumun kayıtlarını sakla
if [ -f conn.log ]; then
    mkdir -p eski && mv conn.log "eski/conn_$(date +%Y%m%d_%H%M%S).log"
fi
SAHIP="$(stat -f %Su "$KOK")"
umask 022
echo "Dinlenen arayüz: $ARAYUZ  →  $HEDEF/conn.log   (durdurmak için Ctrl+C)"
"$ZEEK" -C -i "$ARAYUZ" \
    "tcp_inactivity_timeout=60sec" "udp_inactivity_timeout=20sec" "icmp_inactivity_timeout=20sec" \
    "LogAscii::use_json=F" &
ZPID=$!
trap 'kill $ZPID 2>/dev/null; chown -R "$SAHIP" "$HEDEF" 2>/dev/null; exit 0' INT TERM
wait $ZPID
chown -R "$SAHIP" "$HEDEF" 2>/dev/null || true
