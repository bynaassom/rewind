exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
p=launch()
print(do('devices')['devices'])
r=do('start',device='',second='',fps=30,fight=1,round=1,route='Multiview',pgm=True)
folder=Path(tmp)/'sessao'/'fight-buffer'/r['current']
time.sleep(4.6)
for i in (0,1):
 f=folder/f'input{i}.jpg'
 assert f.read_bytes()[:2]==b'\xff\xd8' and time.time()-f.stat().st_mtime<1
r=do('mark',size=3)
assert len(r['clips'])==1 and r['clips'][0]['name'].startswith('PGM') and not list(folder.glob('B*.ts')),r
do('stop')
quit()
print('PGM + MV OK')
