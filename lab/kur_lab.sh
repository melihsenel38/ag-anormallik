#!/bin/bash
# İzole test laboratuvarını UTM'de kurar: iki hafif Alpine sanal makinesi.
#   lab-sunucu : web (8080) + iperf3 (5201) servisleri, farklı boyutlarda deneme dosyaları
#   lab-istemci: normal trafik üretici (lab/trafik/ betikleriyle sürülür)
# Mac (UTM'nin sanal ağ köprüsü) gözlemcidir.
#
# Kurulum iki aşamalıdır:
#   ./lab/kur_lab.sh            → makineleri "shared" ağda oluşturur; ilk açılışta paketler kurulur
#   ./lab/kur_lab.sh izole      → makineleri durdurup internete kapalı "host" ağına alır
set -euo pipefail
KOK="$(cd "$(dirname "$0")/.." && pwd)"
LAB="$KOK/lab"
IMAJ="$LAB/imajlar/alpine.qcow2"
ANAHTAR="$LAB/anahtar/lab_ed25519"
MAKINELER=(lab-sunucu lab-istemci)

utm() { osascript -e "tell application \"UTM\" to $1"; }

if [ "${1:-}" = "izole" ]; then
    for m in "${MAKINELER[@]}"; do
        /Applications/UTM.app/Contents/MacOS/utmctl stop "$m" 2>/dev/null || true
    done
    sleep 3
    for m in "${MAKINELER[@]}"; do
        osascript <<OSA
tell application "UTM"
    set vm to virtual machine named "$m"
    set c to configuration of vm
    set ag to item 1 of network interfaces of c
    set mode of ag to host
    set network interfaces of c to {ag}
    update configuration of vm with c
end tell
OSA
        echo "$m: host-only (izole) ağa alındı"
    done
    exit 0
fi

[ -f "$IMAJ" ] || { echo "Önce Alpine imajını indirin: $IMAJ"; exit 1; }
mkdir -p "$LAB/anahtar" "$LAB/seed"
[ -f "$ANAHTAR" ] || ssh-keygen -q -t ed25519 -N "" -C "ag-anormallik-lab" -f "$ANAHTAR"
PUB=$(cat "$ANAHTAR.pub")

for m in "${MAKINELER[@]}"; do
    d="$LAB/seed/$m"
    rm -rf "$d" && mkdir -p "$d"
    printf 'instance-id: %s-1\nlocal-hostname: %s\n' "$m" "$m" > "$d/meta-data"
    if [ "$m" = "lab-sunucu" ]; then
        # Kök disk küçük (bulut imajı ~220 MB): içerik ve günlükler RAM'de (tmpfs) tutulur.
        BASLAT='mkdir -p /srv/www /srv/log
mountpoint -q /srv/www || mount -t tmpfs -o size=32m tmpfs /srv/www
mountpoint -q /srv/log || mount -t tmpfs -o size=8m tmpfs /srv/log
for b in 1 4 16 64 256 1024 4096 8192; do
  [ -f /srv/www/dosya_${b}k.bin ] || head -c $((b*1024)) /dev/urandom > /srv/www/dosya_${b}k.bin
done
for i in $(seq 1 30); do echo "<html><body><h1>Sayfa $i</h1><p>Deneme içeriği</p></body></html>" > /srv/www/sayfa$i.html; done
cd /srv/www && nohup python3 -m http.server 8080 >/srv/log/web.log 2>&1 &
nohup iperf3 -s >/srv/log/iperf.log 2>&1 &'
    else
        BASLAT='true'
    fi
    cat > "$d/user-data" <<UD
#cloud-config
hostname: $m
ssh_authorized_keys:
  - $PUB
packages:
  - python3
  - iperf3
  - qemu-guest-agent
write_files:
  - path: /etc/doas.d/lab.conf
    content: |
      permit nopass alpine
  - path: /etc/local.d/lab.start
    permissions: '0755'
    content: |
      #!/bin/sh
$(printf '%s\n' "$BASLAT" | sed 's/^/      /')
runcmd:
  - rc-update add qemu-guest-agent default
  - rc-service qemu-guest-agent start
  - rc-update add local default
  - /etc/local.d/lab.start
UD
    rm -f "$LAB/seed/$m.iso"
    hdiutil makehybrid -quiet -iso -joliet -default-volume-name cidata -o "$LAB/seed/$m.iso" "$d"

    if /Applications/UTM.app/Contents/MacOS/utmctl list | grep -q " $m$"; then
        echo "$m zaten var, atlanıyor"
        continue
    fi
    osascript <<OSA
tell application "UTM"
    set imaj to POSIX file "$IMAJ"
    set seed to POSIX file "$LAB/seed/$m.iso"
    make new virtual machine with properties {backend:qemu, configuration:{name:"$m", architecture:"aarch64", memory:384, cpu cores:1, drives:{{interface:VirtIO, source:imaj}, {interface:VirtIO, source:seed}}, network interfaces:{{mode:shared}}}}
end tell
OSA
    echo "$m oluşturuldu"
done

for m in "${MAKINELER[@]}"; do /Applications/UTM.app/Contents/MacOS/utmctl start "$m" && echo "$m başlatıldı"; done
