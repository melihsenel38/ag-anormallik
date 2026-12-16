#!/bin/bash
# Laboratuvar ağını Zeek ile canlı dinler (ağ arayüzünü okumak root yetkisi ister):
#   sudo ./lab/izle.sh                  # UTM köprüsünün üyelerini (vmenetN) kendisi bulur
#   sudo ./lab/izle.sh vmenet0 vmenet1  # belirli arayüzler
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

# Dinlenecek arayüzler: verilmediyse UTM köprüsünün üyeleri (vmenetN).
# macOS'ta sanal makineler arası trafik köprünün kendi dinleme noktasından geçmez;
# her makinenin vmenet arayüzü ayrı dinlenir. Aynı bağlantı iki arayüzde görülürse
# toplayıcı (src/canli.py) onu bir kez sayar.
ARAYUZLER=("$@")
if [ ${#ARAYUZLER[@]} -eq 0 ]; then
    for a in $(ifconfig -l); do
        case "$a" in bridge1*) ;; *) continue ;; esac
        if ifconfig "$a" | grep -qE "inet 192\.168\.(64|128)\."; then
            ARAYUZLER=($(ifconfig "$a" | awk '/member:/{print $2}'))
            break
        fi
    done
fi
[ ${#ARAYUZLER[@]} -gt 0 ] || { echo "UTM sanal ağ köprüsü bulunamadı: laboratuvar makineleri çalışıyor mu?"; exit 1; }

ZEEK="$(command -v zeek || echo /opt/homebrew/bin/zeek)"
SAHIP="$(stat -f %Su "$KOK")"
mkdir -p "$HEDEF"
# önceki oturumun kayıtlarını sakla
if ls "$HEDEF"/*/conn.log "$HEDEF"/conn.log >/dev/null 2>&1; then
    E="$HEDEF/eski/$(date +%Y%m%d_%H%M%S)"; mkdir -p "$E"
    for f in "$HEDEF"/conn.log "$HEDEF"/*/conn.log; do
        [ -f "$f" ] && mv "$f" "$E/$(basename "$(dirname "$f")")_conn.log"
    done
fi
umask 022
PIDLER=()
for a in "${ARAYUZLER[@]}"; do
    mkdir -p "$HEDEF/$a"
    (cd "$HEDEF/$a" && exec "$ZEEK" -C -i "$a" \
        "tcp_inactivity_timeout=60sec" "udp_inactivity_timeout=20sec" "icmp_inactivity_timeout=20sec" \
        "LogAscii::use_json=F") &
    PIDLER+=($!)
    echo "Dinleniyor: $a  →  $HEDEF/$a/conn.log"
done
chown -R "$SAHIP" "$HEDEF" 2>/dev/null || true
echo "(durdurmak için Ctrl+C)"
trap 'kill "${PIDLER[@]}" 2>/dev/null; chown -R "$SAHIP" "$HEDEF" 2>/dev/null; exit 0' INT TERM
wait
chown -R "$SAHIP" "$HEDEF" 2>/dev/null || true
