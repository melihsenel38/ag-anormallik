#!/bin/bash
# Ağ Gözlem uygulamasını derler ve app/dist/Ağ Gözlem.app paketini oluşturur.
#   ./app/derle.sh            (veri.json yoksa önce Python ile üretir)
set -euo pipefail
KOK="$(cd "$(dirname "$0")/.." && pwd)"
APP="$KOK/app/dist/Ağ Gözlem.app"
VERI="$KOK/data/processed/uygulama/veri.json"

if [ ! -f "$VERI" ]; then
    echo "veri.json üretiliyor…"
    (cd "$KOK" && .venv/bin/python src/uygulama_verisi.py)
fi
if [ ! -f "$KOK/app/AppIcon.icns" ]; then
    (cd "$KOK" && .venv/bin/python app/simge_olustur.py)
fi

swift build -c release --package-path "$KOK/app/AgGozlem"

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$KOK/app/AgGozlem/.build/release/AgGozlem" "$APP/Contents/MacOS/AgGozlem"
cp "$VERI" "$APP/Contents/Resources/veri.json"
cp "$KOK/app/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>Ağ Gözlem</string>
    <key>CFBundleDisplayName</key><string>Ağ Gözlem</string>
    <key>CFBundleExecutable</key><string>AgGozlem</string>
    <key>CFBundleIdentifier</key><string>tr.edu.ahievran.aggozlem</string>
    <key>CFBundleIconFile</key><string>AppIcon</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>0.1</string>
    <key>CFBundleVersion</key><string>1</string>
    <key>CFBundleDevelopmentRegion</key><string>tr</string>
    <key>LSMinimumSystemVersion</key><string>14.0</string>
    <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST
codesign --force --sign - "$APP" >/dev/null
echo "Hazır: $APP"
