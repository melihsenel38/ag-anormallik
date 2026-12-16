#!/bin/bash
# Mac'in (gözlemci) normal davranışı: sunucuya düzenli sağlık kontrolü (10–30 sn arayla).
#   ./lab/trafik/mac_saglik_kontrolu.sh
KOK="$(cd "$(dirname "$0")/../.." && pwd)"
SUNUCU=$("$KOK/.venv/bin/python" -c "
import json; a=json.load(open('$KOK/lab/ag_ayarlari.json'))
print(next(ip for ip, c in a['cihazlar'].items() if c.get('ad') == 'lab-sunucu'))")
echo "Sağlık kontrolü: http://$SUNUCU:8080/  (durdurmak için Ctrl+C)"
while true; do
    curl -s -o /dev/null --max-time 5 "http://$SUNUCU:8080/sayfa$((RANDOM % 30 + 1)).html"
    sleep $((10 + RANDOM % 21))
done
