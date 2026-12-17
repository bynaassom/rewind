exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
import socket
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
 s.bind(('127.0.0.1',0))
 port=s.getsockname()[1]
p=launch()
sender=None
try:
 do('start',device='udp:'+str(port),second='',fps=30,fight=1,round=1)
 time.sleep(.4)
 sender=subprocess.Popen([rt+'/ffmpeg','-nostdin','-v','error','-re','-f','lavfi','-i','testsrc2=size=640x360:rate=30','-vf',r'select=not(between(n\,60\,63))','-fps_mode','passthrough','-t','15','-c:v','libx264','-g','15','-preset','ultrafast','-f','mpegts',f'udp://127.0.0.1:{port}?pkt_size=1316'])
 time.sleep(6)
 r=do('status')
 print(r['health'],r['runs'][0]['seconds'])
 assert r['health'][0]['gaps']==4 and r['health'][1]['gaps']==0
 r=do('mark',size=3)
 assert len(r['clips'])==2 and all(c['frames']==90 for c in r['clips'])
 sender.terminate();sender.wait()
 for second in range(1,18):
    time.sleep(1)
    state=do('status')
    print(second,state['health'][0],state['runs'][0]['seconds'],flush=True)
    if state['runs'][0].get('lost'):break
 print(state['health'],state['warning'])
 assert (state['health'][0]['stale'] or state['health'][0]['waiting']) and not state['health'][1]['stale']
 assert state['runs'][0]['lost']==[0]
 r=do('mark',size=3)
 assert len(r['clips'])==3 and next(x for x in r['clips'] if x['id']==r['id'])['name'].endswith('B')
 do('stop')
finally:
 if sender and sender.poll()==None:sender.terminate();sender.wait()
 quit()
