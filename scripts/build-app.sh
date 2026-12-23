#!/bin/zsh
set -eu
cd -- "${0:A:h:h}"
mkdir -p .build/Agora.iconset Agora.app/Contents/{MacOS,Resources}
export CLANG_MODULE_CACHE_PATH="$PWD/.build/modules"
swift scripts/icon.swift
iconutil -c icns .build/Agora.iconset -o Agora.app/Contents/Resources/Agora.icns
swiftc -O scripts/launcher.swift -o Agora.app/Contents/MacOS/Agora
cat >Agora.app/Contents/Info.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>Agora</string>
<key>CFBundleName</key><string>Agora</string>
<key>CFBundleIdentifier</key><string>local.agora.workspace</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>CFBundleIconFile</key><string>Agora.icns</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
codesign --force --sign - Agora.app
