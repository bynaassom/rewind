"""macOS ABBA: attach the video output before or after replacing the item."""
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
    src = change(src, '  let late =', r'''  let mode = args[5]
  precondition(speed == 1 && ["standard","early"].contains(mode))
  feed.qaEarly = mode == "early"
  precondition(item.status == .unknown)
  var readyAt=0.0, lastUnknown=0.0
  let late =''')
    src = change(src, '   wait(0.005)', '''   if readyAt == 0 {
    let before = CACurrentMediaTime()
    let status = item.status
    if status == .readyToPlay { readyAt = CACurrentMediaTime() }
    else if status == .unknown { lastUnknown = before }
    else { preconditionFailure("item failed") }
   }
   wait(0.005)''')
    src = change(src, '  let duration =', '''  precondition(readyAt > request)
  let duration =''')
    src = change(src, 'let stats = ["startup":startup,', '''let stats = ["warmup":startup,"startup":feed.startupSkipped,
               "startupDelta":feed.startupSkipped-startup,''')
    src = change(src, '["request":request,', '''["mode":mode,"request":request,"bound":feed.qaBound,
      "ready":readyAt,"lastUnknown":max(request,lastUnknown),"firstCopy":feed.qaCopyTime(),''')
    return src


def instrument(source):
    # Main attaches the output once. Sampling sees it only inside bindItem as usual.
    constructor, = [s.strip() for s in source.splitlines()
                    if 'let output=AVPlayerItemVideoOutput(' in s]
    source = change(source,' private var onPrimed:', ''' var qaEarly=false,qaBound=0.0
 private var qaOutput:AVPlayerItemVideoOutput?
 private var qaFirstCopy=0.0
 func qaCopyTime() -> Double {
  sampling.lock();defer {sampling.unlock()}
  return qaFirstCopy
 }
 private var onPrimed:''')
    source = change(source, '  player.replaceCurrentItem(with:item)\n  tick(player)',
                    '''  if qaEarly {
   '''+constructor+'''
   item.add(output)
   qaOutput=output
  }
  player.replaceCurrentItem(with:item)
  tick(player)
  qaBound=CACurrentMediaTime()''')
    source = change(source, '    '+constructor+'\n    attached.add(output);tap=output',
                    '''    if let early=qaOutput {
     tap=early
     qaOutput=nil
    } else {
     '''+constructor+'''
     attached.add(output);tap=output
    }''')
    return change(source, '   reserve.append((target,time,buffer,CACurrentMediaTime()))',
                  '''   let stamp=CACurrentMediaTime()
   if qaFirstCopy==0 {qaFirstCopy=stamp}
   reserve.append((target,time,buffer,stamp))''')


def runner():
    src = original('run.py')
    src = change(src, "str(speed),meta]", "str(speed),meta,mode]")
    src = change(src, "('prepared','written','play')",
                 "('bound','lastUnknown','ready','firstCopy','prepared','written','play')")
    src = change(src, "return dict(sender=meta", "return dict(mode=meta['mode'],sender=meta")
    src = change(src, '    path.write_text(source)',
                 '    from probe import instrument as extend\n    path.write_text(extend(source))')
    src = change(src, 'speed=float(sys.argv[2])', 'speed=1')
    src = change(src, 'trials=[analyze(*receive(clip,speed),speed)]', 'trials=[]')
    src = change(src, 'for _ in range(2):', "for mode in ('standard','early','early','standard'):")
    return change(src, '    trials.append(analyze(*receive(clip,speed),speed))\n', '')


if __name__ == '__main__':
    if not __debug__ or sys.platform != 'darwin' or len(sys.argv)!=2:
        raise SystemExit('macOS, python3 -B qa90/run.py RUNTIME')
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        (path/'Trial.swift').write_text(trial())
        (path/'probe.py').write_bytes(Path(__file__).read_bytes())
        (path/'mac.py').write_text(runner())
        subprocess.run([sys.executable,'-B',path/'mac.py',sys.argv[1]],check=True,
                       env=dict(os.environ, PYTHONOPTIMIZE=''))
