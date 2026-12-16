#!/bin/bash
# Laboratuvar makinelerinin IP adreslerini bulur; lab/ag_ayarlari.json'u ve
# istemcinin hedef sunucu adresini günceller. Makineler çalışırken kullanın:
#   ./lab/kesfet.sh
set -euo pipefail
KOK="$(cd "$(dirname "$0")/.." && pwd)"
ANAHTAR="$KOK/lab/anahtar/lab_ed25519"
SSHOPT=(-i "$ANAHTAR" -o UserKnownHostsFile="$KOK/lab/anahtar/known_hosts" -o StrictHostKeyChecking=accept-new
        -o BatchMode=yes -o ConnectTimeout=3)

# UTM'nin sanal köprüsündeki Mac adresi ve alt ağ
KOPRU=""; MAC_IP=""
for a in $(ifconfig -l); do
    case "$a" in bridge1*) ;; *) continue ;; esac
    ip=$(ifconfig "$a" | awk '/inet 192\.168\./{print $2; exit}')
    [ -n "$ip" ] && { KOPRU="$a"; MAC_IP="$ip"; break; }
done
[ -n "$KOPRU" ] || { echo "UTM sanal köprüsü yok: makineler çalışıyor mu?"; exit 1; }
ONEK="${MAC_IP%.*}"
echo "Köprü: $KOPRU  Mac: $MAC_IP  ağ: $ONEK.0/24"

SUNUCU=""; ISTEMCI=""
for i in $(seq 2 30); do
    ip="$ONEK.$i"
    nc -z -G 1 "$ip" 22 2>/dev/null || continue
    h=$(ssh "${SSHOPT[@]}" "alpine@$ip" hostname 2>/dev/null || true)
    case "$h" in
        lab-sunucu) SUNUCU="$ip" ;;
        lab-istemci) ISTEMCI="$ip" ;;
    esac
done
echo "lab-sunucu: ${SUNUCU:-bulunamadı}   lab-istemci: ${ISTEMCI:-bulunamadı}"
[ -n "$SUNUCU" ] && [ -n "$ISTEMCI" ] || exit 1

"$KOK/.venv/bin/python" - <<PY
import json
from pathlib import Path
p = Path("$KOK/lab/ag_ayarlari.json")
a = json.loads(p.read_text()) if p.exists() else {}
aglar = set(a.get("ic_aglar", [])) | {"$ONEK.0/24"}
a["ic_aglar"] = sorted(aglar)
a["cihazlar"] = {
    "$MAC_IP": {"ad": "Mac (gözlemci)", "rol": "Gözlemci ve yönetim (UTM ağ geçidi)"},
    "$SUNUCU": {"ad": "lab-sunucu", "rol": "Sunucu: web (8080) + iperf3 (5201)"},
    "$ISTEMCI": {"ad": "lab-istemci", "rol": "İstemci: normal kullanıcı trafiği"},
}
a["kopru"] = "$KOPRU"
p.write_text(json.dumps(a, ensure_ascii=False, indent=2) + "\n")
print("Güncellendi:", p)
PY
# sunucunun arka plan davranışı için adresler
ssh "${SSHOPT[@]}" "alpine@$SUNUCU" "doas sh -c 'echo $ISTEMCI > /etc/lab_istemci; echo $MAC_IP > /etc/lab_mac; pkill -f \"[s]unucu_arka_plan\"; [ -x /usr/local/bin/sunucu_arka_plan.sh ] && setsid /usr/local/bin/sunucu_arka_plan.sh </dev/null >/dev/null 2>&1 &'" || true
# istemcinin hedefini güncelle ve normal trafiği yeniden başlat
ssh "${SSHOPT[@]}" "alpine@$ISTEMCI" "doas sh -c 'echo $SUNUCU > /etc/lab_sunucu; pkill -f \"[n]ormal_trafik\"; /etc/local.d/trafik.start'"
echo "Normal trafik $ISTEMCI → $SUNUCU yeniden başlatıldı"
