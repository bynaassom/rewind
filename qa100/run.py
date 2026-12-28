#!/usr/bin/env python3
"""QA100 native guarded feed-before-window bench; source pinned to QA99."""
from pathlib import Path
import os, subprocess, sys, tempfile
PIN='70513a14ad37366c78b2c255b2360dbd83cd5110'
BASE='fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
def pinned(path): return subprocess.check_output(['git','show',f'{PIN}:{path}'],text=True)
def replace_once(text,old,new):
    if text.count(old)!=1: raise ValueError(f'expected exactly one source anchor: {old!r}')
    return text.replace(old,new)
qa91={'__name__':'qa100_import'}
exec(compile(pinned('qa91/run.py'),f'{PIN}:qa91/run.py','exec'),qa91)
def trial_source():
    src=qa91['probe']['trial']()
    block=r'''  let condition = args[6]
  let warmupURL = URL(fileURLWithPath:args[7])
  precondition(["A","B"].contains(condition))
  precondition(player.currentItem == nil, "player must be empty before QA100 window")
  feed.qaWindowActive = true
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
  let warmupReadyMs = condition == "B" ? (warmupReadyAt-windowStart)*1000 : -1.0
  let warmupCostMs = condition == "B" ? (CACurrentMediaTime()-windowStart)*1000 : 0.0
  let elapsed = CACurrentMediaTime()-windowStart
  if elapsed < 0.100 { wait(0.100-elapsed) }
  let windowEnd = CACurrentMediaTime()
  let itemNilBeforeRelease = player.currentItem == nil
  let playerRateAtRelease = player.rate
  let firstCopyDuringWindow = feed.qaCopyTime()
  let guardActiveAtRelease = feed.qaWindowActive
  precondition(itemNilBeforeRelease && playerRateAtRelease == 0 && firstCopyDuringWindow == 0 && guardActiveAtRelease)
  feed.qaWindowActive = false
'''
    src=replace_once(src,'  try feed.start(player,executable:URL(fileURLWithPath:args[2]))','  let feedStart = CACurrentMediaTime()\n  try feed.start(player,executable:URL(fileURLWithPath:args[2]))')
    src=replace_once(src, "  let speed = Double(args[3])!", block + "  let planStart = CACurrentMediaTime()\n  let speed = Double(args[3])!")
    src=replace_once(src,'  let report:[String:Any] = ["mode":mode,"request":request,','''  let report:[String:Any] = ["mode":mode,"condition":condition,"pid":ProcessInfo.processInfo.processIdentifier,
      "feed_start":feedStart,"plan_start":planStart,"feed_ms":(windowStart-feedStart)*1000,"plan_gap_ms":(planStart-windowEnd)*1000,
      "guard_active_at_release":guardActiveAtRelease,"first_copy_during_window":firstCopyDuringWindow,"player_rate_at_release":playerRateAtRelease,
      "plan_ms":(request-planStart)*1000,"sender_precue":["late":late,"full":full,"expired":expired,"replaced":replaced,"startup":startup],
      "warmup":["performed":condition == "B","player_same":true,"muted":player.isMuted,"played":false,"clip":"Y+256",
        "window_start":windowStart,"window_end":windowEnd,"window_ms":(windowEnd-windowStart)*1000,
        "ready_ms":warmupReadyMs,"cost_ms":warmupCostMs,"item_removed":warmupRemoved,"current_item_nil":itemNilBeforeRelease],
      "request":request,''')
    return src
def runner_source(order=None):
    order=order or os.environ.get('QA100_ORDER','ABBA')
    if order not in ('ABBA','BAAB'): raise ValueError('order must be ABBA or BAAB')
    sequence=tuple(order)
    src=qa91['runner']()
    src=replace_once(src,'                while time.monotonic()<deadline:\n','                while time.monotonic()<deadline:\n                    if shutil.disk_usage(root).free < 6*1024**3: raise RuntimeError("QA100 temporary-space guard below 6 GiB")\n')
    src=replace_once(src,'with tempfile.TemporaryDirectory() as tmp:\n    root=Path(tmp)\n','with tempfile.TemporaryDirectory() as tmp:\n    root=Path(tmp)\n    free=shutil.disk_usage(root).free\n    if free < 8*1024**3 or free-2*1024**3 < 6*1024**3: raise SystemExit("QA100 preflight needs >=8 GiB free and <2 GiB reserved budget")\n')
    src=replace_once(src,'def receive(src,speed):','def receive(src,speed,condition):')
    src=replace_once(src,"with sp.Popen([root/'trial',src.name,rt/'ffmpeg',str(speed),meta,mode]) as p:","with sp.Popen([root/'trial',src.name,rt/'ffmpeg',str(speed),meta,'standard',condition,(c.DATA/'Y.mp4').resolve()]) as p:")
    src=replace_once(src,"return dict(mode=meta['mode'],sender=meta['sender'],stages_ms=times_ms,ids=ids,","return dict(mode=meta['mode'],condition=meta['condition'],warmup=meta['warmup'],plan_ms=meta['plan_ms'],request=meta['request'],pid=meta['pid'],process_new=True,feed_start=meta['feed_start'],plan_start=meta['plan_start'],feed_ms=meta['feed_ms'],plan_gap_ms=meta['plan_gap_ms'],guard_active_at_release=meta['guard_active_at_release'],first_copy_during_window=meta['first_copy_during_window'],player_rate_at_release=meta['player_rate_at_release'],sender_precue=meta['sender_precue'],sender=meta['sender'],received_y_ids=sum(257<=marker<=436 for marker in ids),stages_ms=times_ms,ids=ids,")
    src=replace_once(src,"for mode in ('early','standard','standard','early'):","for condition in SEQUENCE:")
    src=replace_once(src,'def receive(src,speed,condition):','SEQUENCE='+repr(sequence)+'\ndef receive(src,speed,condition):')
    src=replace_once(src,'sample=receive(clip,speed)','sample=receive(clip,speed,condition)')
    src=replace_once(src,"    speed=1\n    assert speed in (1,.5)","    y=c.DATA/'Y.mp4'\n    alt=bars.replace('d=3,drawbox','d=3,hflip,drawbox')\n    alt+=',drawbox=x=960:y=500:w=120:h=80:c=white:t=fill'\n    ff('-f','lavfi','-i',alt,'-c:v','libx264','-threads','2','-preset','ultrafast','-g','30','-bf','0',y)\n    assert decode(y)==list(range(257,437))\n    speed=1\n    assert speed in (1,.5)")
    src=replace_once(src,"trials.append(dict(analyze(*sample,speed),recorded_seconds=[start,end],health=health))","row=dict(analyze(*sample,speed),recorded_seconds=[start,end],health=health)\n            row['id2_total_from_deadline_ms']=(row['request']-row['warmup']['window_start'])*1000-100+row['arrival_ms'][row['ids'].index(2)]\n            trials.append(row)")
    src=replace_once(src,"print(json.dumps(dict(base=BASE,speed=speed,capture_ids_checked=720,trials=trials),separators=(',',':')))","print(json.dumps(dict(base=BASE,speed=speed,order=list(SEQUENCE),window_ms=100,qaEarly=False,replay_ids_checked=720,capture_ids_checked=720,trials=trials),separators=(',',':')))")
    # Patch only the generated temporary Output.swift after its QA91 instrumentation.
    src=replace_once(src,"    instrument(root/'Output.swift')\n","""    instrument(root/'Output.swift')
    qa_output=(root/'Output.swift').read_text()
    qa_bind='if attached !== player.currentItem || (tap != nil && player.currentItem==nil) {'
    if qa_output.count(qa_bind)!=1: raise RuntimeError('QA100 Output.swift bind anchor missing/duplicated')
    if qa_output.count('final class LocalFeed {')!=1: raise RuntimeError('QA100 LocalFeed anchor missing/duplicated')
    qa_output=qa_output.replace('final class LocalFeed {','final class LocalFeed {\\n var qaWindowActive=false',1)
    qa_output=qa_output.replace(qa_bind,'if !qaWindowActive && (attached !== player.currentItem || (tap != nil && player.currentItem==nil)) {',1)
    (root/'Output.swift').write_text(qa_output)
""")
    return src
def main():
    if not __debug__ or sys.platform!='darwin' or len(sys.argv)!=2: raise SystemExit('macOS, Python without -O: python3 -B qa100/run.py RUNTIME')
    runtime=Path(sys.argv[1]).resolve(strict=True)
    if not runtime.is_dir(): raise SystemExit('runtime directory required')
    with tempfile.TemporaryDirectory(prefix='qa100-') as folder:
        path=Path(folder); (path/'Trial.swift').write_text(trial_source()); (path/'probe.py').write_text(qa91['source']); (path/'mac.py').write_text(runner_source())
        subprocess.run([sys.executable,'-B',str(path/'mac.py'),str(runtime)],check=True,env=dict(os.environ,PYTHONOPTIMIZE=''))
if __name__=='__main__': main()
