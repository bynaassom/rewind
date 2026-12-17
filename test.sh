#!/bin/bash
set -eu
cd "$(dirname "$0")"
D=$(mktemp -d)
sed '/@main struct Rewind/,$d' Rewind.swift >"$D/Core.swift"
sed -i '' "s|^let home = .*|let home = URL(fileURLWithPath:\"$D\")|" "$D/Core.swift"
mkdir "$D/sessao"
ffmpeg -v error -f lavfi -i "color=black:s=640x360:r=60,drawbox=x=0:y=0:w=320:h=360:color=white:t=fill:enable=mod(n\,2)" -t 5 -c:v libx264 -preset ultrafast "$D/sessao/demo.mp4"
swiftc -suppress-warnings "$D/Core.swift" Extras.swift Effects.swift Motion.swift Inputs.swift Output.swift Test.swift -o "$D/test"
"$D/test" demo.mp4
ffprobe -v error -show_entries stream=width,height,r_frame_rate,nb_frames,duration "$D/sessao/check.mp4"
python3 - "$D/sessao/check.mp4" <<'PY'
import sys,subprocess
def pixels(x):
 return subprocess.check_output(['ffmpeg','-v','error','-i',sys.argv[1],'-vf',f'crop=100:100:{x}:100,scale=1:1,format=gray','-f','rawvideo','-'])
a,b=pixels(100),pixels(1080)
assert len(a)==288 and all(abs(x-y)<5 for x,y in zip(a,[0,64,128,191,255]))
assert max(b[:48])<5 and min(a[44:48])>248 and max(b[48:287])>245 and b[-1]<5
print('Fusão, limite de corte e zoom OK')
PY
