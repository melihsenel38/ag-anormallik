#!/bin/sh
# lab-sunucu'nun kendi normal davranışı: istemciye ara sıra ping, Mac'e (gözlemci)
# küçük syslog benzeri UDP mesajları. Gerçek sunucuların izleme/günlük trafiğine benzer.
ISTEMCI="$(cat /etc/lab_istemci 2>/dev/null)"
MAC="$(cat /etc/lab_mac 2>/dev/null)"
while true; do
    [ -n "$ISTEMCI" ] && ping -c 1 -q "$ISTEMCI" >/dev/null 2>&1
    [ -n "$MAC" ] && echo "<14>lab-sunucu: durum normal yuk=$((RANDOM % 100))" | nc -u -w 1 "$MAC" 514 >/dev/null 2>&1
    sleep $((15 + RANDOM % 30))
done
