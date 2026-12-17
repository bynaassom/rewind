exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
files=[]
for i in range(4):
 path=tmp+'/cam '+str(i)+('.mov' if i%2 else '.mp4')
 files.append(path)
 subprocess.run([rt+'/ffmpeg','-v','error','-f','lavfi','-i','color=red:s=320x180:r=30:d=5,drawbox=color=blue:t=fill:enable=gte(t\\,2)',*(['-f','lavfi','-i','sine=d=5','-c:a','aac'] if i%2 else []),'-c:v','libx264',path],check=True)
p=launch()
try:
 r=do('tails',paths=files,fight=1,round=1,size=3)
 print([(x['name'],x['frames']) for x in r['clips']])
 assert len(r['clips'])==4 and all(x['frames']==180 for x in r['clips'])
 for f in (Path(tmp)/'sessao').glob('*.mp4'):
    assert subprocess.check_output([rt+'/ffmpeg','-v','error','-i',str(f),'-frames:v','1','-vf','scale=1:1','-pix_fmt','rgb24','-f','rawvideo','-'])[2]>220
 p.stdin.write(json.dumps(dict(op='tails',paths=files[:3]+[tmp+'/missing.mov'],fight=1,round=1,size=3))+'\n');p.stdin.flush()
 assert 'error' in json.loads(p.stdout.readline())
 assert len(do('state')['clips'])==4 and len(list((Path(tmp)/'sessao').glob('*.mp4')))==4
 print('OK')
finally:quit()
