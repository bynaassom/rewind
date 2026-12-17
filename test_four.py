exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
p=launch()
try:
 for count in (3,4):
    do('start',device='',second='',third='',fourth='' if count==4 else None,fps=30,fight=1,round=1)
    time.sleep(5)
    r=do('mark',size=3)
    print(count,len(r['clips']),len(r['angles']))
    assert len(r['clips'])==(3 if count==3 else 7) and len(r['angles'])==len(r['clips'])
    assert all(x['frames']==90 for x in r['clips'])
    do('stop')
finally:quit()
