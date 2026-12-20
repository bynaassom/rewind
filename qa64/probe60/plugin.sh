set -eu
cd probe60
p=rewind-lab.plugin/Contents
mkdir -p "$p/MacOS" "$p/Resources"
python3 - <<'PY'
import plistlib
plistlib.dump(dict(CFBundleExecutable='rewind-lab',CFBundleIdentifier='br.rewind.lab60',CFBundleName='REWIND Replay Lab',CFBundlePackageType='BNDL',CFBundleVersion='60',CFBundleShortVersionString='0.1'),open('rewind-lab.plugin/Contents/Info.plist','wb'))
PY
clang -O2 -bundle -I. -Iobs-studio-32.1.0/libobs -Isimde-0.8.2 -F/Applications/OBS.app/Contents/Frameworks -framework libobs source.c -o "$p/MacOS/rewind-lab"
codesign -f -s - rewind-lab.plugin
codesign --verify --strict rewind-lab.plugin
