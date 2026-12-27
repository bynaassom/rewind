"""macOS only. Reuse QA88 with four loaded cues and one variable."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

PIN = '83f182d1c6e0c82f98be78cb1da4059aa2a2f69d'


def original(file):
    return subprocess.check_output(['git','show',f'{PIN}:qa88/{file}'],text=True)


def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old,new)


def trial():
    src = original('Trial.swift')
    src = change(src, '  item.videoComposition = video', '''  let mode = args[5]
  precondition(speed == 1 && ["standard","direct"].contains(mode))
  if mode == "standard" {item.videoComposition = video}''')
    src = change(src, 'let stats = ["startup":startup,', '''let stats = ["warmup":startup,"startup":feed.startupSkipped,
               "startupDelta":feed.startupSkipped-startup,''')
    src = change(src, '["request":request,', '["mode":mode,"request":request,"bound":feed.qaBound,')
    return src


def runner():
    src = original('run.py')
    src = change(src, "str(speed),meta]", "str(speed),meta,mode]")
    src = change(src, "('prepared','written','play')", "('bound','prepared','written','play')")
    src = change(src, "return dict(sender=meta", "return dict(mode=meta['mode'],sender=meta")
    src = change(src, 'var qaPrepared=0.0', 'var qaBound=0.0,qaPrepared=0.0')
    src = change(src, '    path.write_text(source)', '''    before = "  player.replaceCurrentItem(with:item)\\n  tick(player)"
    assert source.count(before)==1
    path.write_text(source.replace(before,before+"\\n  qaBound=CACurrentMediaTime()"))''')
    src = change(src, 'speed=float(sys.argv[2])', 'speed=1')
    src = change(src, 'trials=[analyze(*receive(clip,speed),speed)]', 'trials=[]')
    src = change(src, 'for _ in range(2):', "for mode in ('standard','direct','direct','standard'):")
    src = change(src, '    trials.append(analyze(*receive(clip,speed),speed))\n', '')
    return src


if __name__ == '__main__':
    if not __debug__ or sys.platform != 'darwin' or len(sys.argv)!=2:
        raise SystemExit('macOS, python3 -B qa89/run.py RUNTIME')
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        (path/'Trial.swift').write_text(trial())
        (path/'mac.py').write_text(runner())
        subprocess.run([sys.executable,'-B',path/'mac.py',sys.argv[1]],check=True,
                       env=dict(os.environ, PYTHONOPTIMIZE=''))
