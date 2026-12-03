#!/bin/bash
# Ricostruisce Ngtype.app da server.py, static/ e mac/main.swift. Da rilanciare dopo ogni modifica al codice.
set -euo pipefail
cd "$(dirname "$0")"
APP="Ngtype.app"
DATI="$(pwd)/database"          # il database resta qui, accanto ai sorgenti, anche se sposti l'app
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/app/static"

cp server.py "$APP/Contents/Resources/app/"
cp static/index.html static/font-dm.css static/icona.svg "$APP/Contents/Resources/app/static/"

# icona (crema): PNG con sfondo trasparente, poi .icns
xcrun swift risorse/svg2png.swift risorse/icona.svg risorse/icona.png
SET="$(mktemp -d)/Ngtype.iconset"; mkdir -p "$SET"
for s in 16 32 128 256 512; do
  sips -z $s $s risorse/icona.png --out "$SET/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) risorse/icona.png --out "$SET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$SET" -o "$APP/Contents/Resources/Ngtype.icns"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Ngtype</string>
  <key>CFBundleDisplayName</key><string>Ngtype</string>
  <key>CFBundleIdentifier</key><string>it.nglab.ngtype</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>Ngtype</string>
  <key>CFBundleIconFile</key><string>Ngtype</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>NSHumanReadableCopyright</key><string>NgLab</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NgtypeDati</key><string>${DATI}</string>
</dict>
</plist>
PLIST

xcrun swiftc -O -o "$APP/Contents/MacOS/Ngtype" mac/main.swift -framework Cocoa -framework WebKit
codesign --force --options runtime --sign - "$APP"
codesign --verify --strict "$APP"
echo "Creata $(pwd)/$APP"
