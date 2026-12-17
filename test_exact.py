exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
def hashes(f):
 result=subprocess.check_output([rt+'/ffmpeg','-v','error','-i',str(f),'-map','0:v','-fps_mode','passthrough','-f','framemd5','-'],text=True)
 return [x.split(',')[-1] for x in result.splitlines() if x and not x.startswith('#')]
p=launch()
try:
 for fps in [30,60]:
    key=do('start',device='',fps=fps,fight=1,round=1)['current']
    time.sleep(4.5)
    r=do('mark',key=key,end=3,size=3)
    do('stop')
    folder=Path(tmp)/'sessao'
    original=sum([hashes(folder/'fight-buffer'/key/f'{i:08}.ts') for i in range(3)],[])
    output=hashes(folder/Path(next(c for c in r['clips'] if c['id']==r['id'])['url']).name)
    assert len(output)==3*fps and output==original
    print(fps,len(output),'identical')
finally:quit()
