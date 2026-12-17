exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
p=launch()
try:
 key=do('start',device='',second='',third='',fourth='',fps=60,fight=1,round=1)['current']
 time.sleep(5)
 for i in range(3):
    start=time.monotonic()
    r=do('mark',key=key,end=4,size=3)
    print('fixed',time.monotonic()-start,flush=True)
    assert len(r['clips'])==4*(i+1) and all(x['frames']==180 for x in r['clips'])
 do('stop')
finally:quit()
