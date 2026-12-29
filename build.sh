#!/bin/bash
set -eu
cd "$(dirname "$0")"
APP=REWIND.app
if [ -e "$APP" ]; then
 echo "Mova o REWIND.app anterior para fora da pasta antes de recompilar." >&2
 exit 1
fi
C="$APP/Contents"
mkdir -p "$C/MacOS" "$C/Resources/engine/backend" AppIcon.iconset
cp engine/{main,profiles,network,health,calibration,tails,console,fightbuffer,diagnostics,initdb,replay,integrations}.py "$C/Resources/engine/"
cp engine/backend/{angles,catalog}.py "$C/Resources/engine/backend/"
for i in 16 32 128 256 512; do
 sips -z $i $i icon.png --out AppIcon.iconset/icon_${i}x${i}.png >/dev/null
 sips -z $((2*i)) $((2*i)) icon.png --out AppIcon.iconset/icon_${i}x${i}@2x.png >/dev/null
done
iconutil -c icns AppIcon.iconset -o "$C/Resources/AppIcon.icns"
cp Info.plist "$C"
swiftc -parse-as-library -suppress-warnings Rewind.swift ConsoleDiagnostics.swift SyncDiagnostics.swift HighlightsSupport.swift MulticamSupport.swift Extras.swift Effects.swift Motion.swift Inputs.swift Output.swift ProgramGuard.swift SoloOperator.swift -o "$C/MacOS/REWIND"
/opt/homebrew/bin/python3 bundle.py
if [ -n "${NDI_INCLUDE:-}" ]; then bash ndi-build.sh; fi
cargo rustc --release --locked --manifest-path replay-core/Cargo.toml --lib --crate-type cdylib
cargo build --release --locked --manifest-path replay-core/Cargo.toml
cp replay-core/target/release/librwnd.dylib "$C/Resources/runtime/"
codesign -s - --force "$C/Resources/runtime/librwnd.dylib"
cp replay-core/target/release/rwnd "$C/Resources/runtime/rwnd"
codesign -s - --force "$C/Resources/runtime/rwnd"
codesign -s - --force "$APP"
codesign --verify --strict "$APP"
