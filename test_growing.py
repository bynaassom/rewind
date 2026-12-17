exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
f=tmp+'/growing.mp4'
writer=subprocess.Popen([rt+'/ffmpeg','-nostdin','-v','error','-re','-f','lavfi','-i','testsrc2=size=640x360:rate=30','-t','18','-c:v','libx264','-preset','ultrafast','-g','30','-movflags','frag_keyframe+empty_moov+default_base_moof','-flush_packets','1',f])
p=launch()
try:
 time.sleep(5.5)
 initial=Path(f).stat().st_size
 r=do('tails',paths=[f],size=3,fight=1,round=1)
 assert r['clips'][0]['frames']==180
 time.sleep(1.5)
 assert writer.poll() is None and Path(f).stat().st_size>initial
 print('Growing MP4 OK')
finally:
 quit()
 writer.terminate();writer.wait()
