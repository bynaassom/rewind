"""Isolated four-source synthetic capture. No device access."""
exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
p=launch()
try:
    do('start',device='',second='',third='',fourth='',fps=60,fight=1,round=1,fullHD=True)
    time.sleep(7)
    r=do('status')
    print(r['health'],r['runs'][0]['seconds'],flush=True)
    result=do('mark',size=3)
    do('stop')
    assert len(result['clips'])==4
    for c in result['clips']:
        info=subprocess.check_output([rt+'/ffprobe','-v','error','-select_streams','v:0',
            '-count_frames','-show_entries','stream=width,height,r_frame_rate,nb_read_frames',
            '-of','csv=p=0',Path(tmp)/'sessao'/Path(c['url']).name],timeout=15)
        assert info.strip()==b'1920,1080,60/1,180',info
    print('PASS four 1080p60 clips')
finally:
    quit()
