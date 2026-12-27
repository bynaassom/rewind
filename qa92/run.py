"""Compare two consecutive standard cues in each of two macOS playout processes."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PIN = '70513a14ad37366c78b2c255b2360dbd83cd5110'
previous = subprocess.check_output(['git','show',PIN+':qa91/run.py'],text=True)
qa91 = {'__name__':'qa91'}
exec(compile(previous,'qa91/run.py','exec'),qa91)
change = qa91['change']
qa90 = qa91['probe']


def trial():
    src = qa90['trial']()
    src = change(src, '  let cut =', '''  var reports = [[String:Any]]()
  for _ in 0..<2 {
  let planStart = CACurrentMediaTime()
  let cut =''')
    src = change(src, '  feed.qaEarly = mode == "early"', '  precondition(mode == "standard")')
    src = change(src, '  let request =', '''  precondition(player.currentItem == nil && !failed && feed.primeDirectOBS)
  let request =''')
    # Read the per-item timestamps on main before clearing or stopping the feed.
    report, = [line for line in src.splitlines() if 'let report:' in line]
    start = src.index(report)
    end = src.index('  try JSONSerialization',start)
    block = src[start:end].replace('["mode":mode','["planStart":planStart,"mode":mode')
    src = src[:start]+src[end:]
    src = change(src, '  wait(0.35)', '''  precondition(duration >= 3/speed-0.0001 && !failed && play > request)
'''+block+'''  reports.append(report)
  wait(0.35)''')
    src = change(src,'  feed.stop()', '  }\n  feed.stop()')
    src = change(src,'duration >= 3/speed-0.0001 && feed.deliveryStats','reports.count == 2 && feed.deliveryStats')
    return change(src,'withJSONObject:report)', 'withJSONObject:reports)')


def instrument(source):
    # Reset only the first-copy probe, under bindItem's sampling lock.
    src = qa90['instrument'](source)
    return change(src,'   reserve.removeAll();tap=nil;attached=item',
                  '   qaFirstCopy=0\n   reserve.removeAll();tap=nil;attached=item')


def runner():
    src = qa91['runner']()
    src = change(src,"('early','standard','standard','early')","('standard','standard')")
    src = change(src, 'end-start>=3/speed','end-start>=6/speed')
    src = change(src, '    times_ms = {k:', '''    assert len(meta)==2
    first, second = meta
    def report(m):
        keys = ('bound','lastUnknown','ready','firstCopy','prepared','written','play')
        return dict(mode=m['mode'],sender=m['sender'],
                    plan_ms=round((m['request']-m['planStart'])*1000,3),
                    stages_ms={k:round((m[k]-m['request'])*1000,3) for k in keys})
    meta = first
    delta = round((second['request']-first['request'])*1000,3)
    times_ms = {k:''')
    start = src.index('    times_ms =')
    end = src.index('arrival_ms=[',start)
    return src[:start]+'''    return dict(cues=[report(first),report(second)],delta_ms=delta,ids=ids,
                '''+src[end:]


if __name__ == '__main__':
    if not __debug__ or sys.platform!='darwin' or len(sys.argv)!=2:
        raise SystemExit('macOS, python3 -B qa92/run.py RUNTIME')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path/'Trial.swift').write_text(trial())
        (path/'probe.py').write_bytes(Path(__file__).read_bytes())
        (path/'mac.py').write_text(runner())
        subprocess.run([sys.executable,'-B',path/'mac.py',sys.argv[1]],check=True,
                       env=dict(os.environ,PYTHONOPTIMIZE=''))
