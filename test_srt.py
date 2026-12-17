exec(open('test_udp.py').read().split('sender=None')[0])
sender=bridge=None
try:
 do('start',device='srt:'+str(port),fps=30,fight=1,round=1)
 time.sleep(.6)
 sender=subprocess.Popen([rt+'/ffmpeg','-v','error','-re','-f','lavfi','-i','testsrc2=size=640x360:rate=30','-t','12','-c:v','libx264','-g','15','-preset','ultrafast','-f','mpegts','-'],stdout=-1)
 bridge=subprocess.Popen([rt+'/srt-live-transmit','-c:1316','file://con',f'srt://127.0.0.1:{port}?mode=caller'],stdin=sender.stdout,stdout=subprocess.DEVNULL)
 sender.stdout.close()
 time.sleep(7)
 r=do('status');print(r['health'],r['runs'][0]['seconds'])
 r=do('mark',size=3)
 assert len(r['clips'])==1 and r['clips'][0]['frames']==90
 print('SRT 90 frames OK')
 do('stop')
finally:
 for child in (bridge,sender):
    if child and child.poll()==None:child.kill();child.wait()
 quit()
