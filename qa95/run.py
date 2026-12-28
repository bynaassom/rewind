#!/usr/bin/env python3
"""Short native QA95 BAAB run; derives QA91 instrumentation from its pinned commit."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

PIN = '70513a14ad37366c78b2c255b2360dbd83cd5110'
BASE = 'fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'


def pinned(path):
    return subprocess.check_output(['git', 'show', f'{PIN}:{path}'], text=True)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'expected exactly one source anchor: {old!r}')
    return text.replace(old, new)


qa91 = {'__name__': 'qa94_import'}
exec(compile(pinned('qa91/run.py'), f'{PIN}:qa91/run.py', 'exec'), qa91)


def trial_source():
    src = qa91['probe']['trial']()
    warmup = r'''  let condition = args[6]
  let warmupURL = URL(fileURLWithPath:args[7])
  precondition(["A","B"].contains(condition))
  let windowStart = CACurrentMediaTime()
  var warmupReadyAt = 0.0
  var warmupRemoved = false
  if condition == "B" {
   let warmItem = AVPlayerItem(url:warmupURL)
   player.replaceCurrentItem(with:warmItem)
   let deadline = windowStart + 0.250
   while warmItem.status == .unknown && CACurrentMediaTime() < deadline { wait(0.005) }
   precondition(warmItem.status == .readyToPlay, "warm-up readiness timeout/failure")
   warmupReadyAt = CACurrentMediaTime()
   player.pause()
   player.replaceCurrentItem(with:nil)
   warmupRemoved = true
   precondition(player.currentItem == nil, "warm-up item contamination")
  }
  let elapsed = CACurrentMediaTime() - windowStart
  if elapsed < 1.0 { wait(1.0 - elapsed) }
  let windowEnd = CACurrentMediaTime()
  let warmupCurrentItemNil = player.currentItem == nil
  let warmupReadyMs = condition == "B" ? (warmupReadyAt - windowStart) * 1000 : -1.0
  let warmupCostMs = condition == "B" ? (warmupReadyAt - windowStart) * 1000 : 0.0
'''
    src = replace_once(src,
        '  try feed.start(player,executable:URL(fileURLWithPath:args[2]))',
        warmup + '  try feed.start(player,executable:URL(fileURLWithPath:args[2]))')
    src = replace_once(src,
        '  let speed = Double(args[3])!',
        '  let planStart = CACurrentMediaTime()\n  let speed = Double(args[3])!')
    src = replace_once(src,
        '  let report:[String:Any] = ["mode":mode,"request":request,',
        '''  let report:[String:Any] = ["mode":mode,"condition":condition,"pid":ProcessInfo.processInfo.processIdentifier,"plan_ms":(request-planStart)*1000,
      "warmup":["performed":condition == "B","player_same":true,"muted":player.isMuted,
        "played":false,"clip":"Y+256","window_start":windowStart,"window_end":windowEnd,
        "window_ms":(windowEnd-windowStart)*1000,"ready_ms":warmupReadyMs,"cost_ms":warmupCostMs,
        "item_removed":warmupRemoved,"current_item_nil":warmupCurrentItemNil],
      "request":request,''')
    return src


def runner_source():
    src = qa91['runner']()
    src = replace_once(src,
        '                while time.monotonic()<deadline:\n',
        '                while time.monotonic()<deadline:\n                    if shutil.disk_usage(root).free < 6*1024**3: raise RuntimeError("QA94 temporary-space guard below 6 GiB")\n')
    src = replace_once(src,
        'with tempfile.TemporaryDirectory() as tmp:\n    root=Path(tmp)\n',
        'with tempfile.TemporaryDirectory() as tmp:\n    root=Path(tmp)\n    free=shutil.disk_usage(root).free\n    if free < 8*1024**3 or free-2*1024**3 < 6*1024**3: raise SystemExit("QA94 preflight needs >=8 GiB free and <2 GiB reserved budget")\n')
    src = replace_once(src, 'def receive(src,speed):', 'def receive(src,speed,condition):')
    src = replace_once(src,
        "with sp.Popen([root/'trial',src.name,rt/'ffmpeg',str(speed),meta,mode]) as p:",
        "with sp.Popen([root/'trial',src.name,rt/'ffmpeg',str(speed),meta,'standard',condition,(c.DATA/'Y.mp4').resolve()]) as p:")
    src = replace_once(src,
        "return dict(mode=meta['mode'],sender=meta['sender'],stages_ms=times_ms,ids=ids,",
        "return dict(mode=meta['mode'],condition=meta['condition'],warmup=meta['warmup'],plan_ms=meta['plan_ms'],request=meta['request'],pid=meta['pid'],process_new=True,sender=meta['sender'],stages_ms=times_ms,ids=ids,")
    src = replace_once(src, "for mode in ('early','standard','standard','early'):",
                       "for condition in ('B','A','A','B'):")
    src = replace_once(src, 'sample=receive(clip,speed)', 'sample=receive(clip,speed,condition)')
    src = replace_once(src,
        "    speed=1\n    assert speed in (1,.5)",
        '''    y = c.DATA/'Y.mp4'
    alt = bars.replace('d=3,drawbox', 'd=3,hflip,drawbox')
    alt += ',drawbox=x=960:y=500:w=120:h=80:c=white:t=fill'
    ff('-f','lavfi','-i',alt,'-c:v','libx264','-threads','2','-preset','ultrafast','-g','30','-bf','0',y)
    assert decode(y)==list(range(257,437))
    speed=1
    assert speed in (1,.5)''')
    src = replace_once(src,
        "print(json.dumps(dict(base=BASE,speed=speed,capture_ids_checked=720,trials=trials),separators=(',',':')))" ,
        "print(json.dumps(dict(base=BASE,speed=speed,order=['B','A','A','B'],window_ms=1000,qaEarly=False,replay_ids_checked=720,capture_ids_checked=720,trials=trials),separators=(',',':')))" )
    return src


def main():
    if not __debug__ or sys.platform != 'darwin' or len(sys.argv) != 2:
        raise SystemExit('macOS, Python without -O: python3 -B qa94/run.py RUNTIME')
    runtime = Path(sys.argv[1]).resolve(strict=True)
    if not runtime.is_dir():
        raise SystemExit('runtime directory required')
    with tempfile.TemporaryDirectory(prefix='qa94-') as folder:
        path = Path(folder)
        (path/'Trial.swift').write_text(trial_source())
        (path/'probe.py').write_text(qa91['source'])
        (path/'mac.py').write_text(runner_source())
        subprocess.run([sys.executable, '-B', str(path/'mac.py'), str(runtime)], check=True,
                       env=dict(os.environ, PYTHONOPTIMIZE=''))


if __name__ == '__main__':
    main()
