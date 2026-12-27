"""Check per-input scope without invoking devices, codecs or a platform runtime."""
from pathlib import Path
from unittest.mock import patch
import os, sys, tempfile

with tempfile.TemporaryDirectory() as temp:
    os.environ['REWIND_HOME']=temp
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
    import console as c
    cases=[
        ('linux',4,True,60,'DDDD','1111'),
        ('linux',4,True,60,'DBDB','1010'),
        ('linux',4,True,60,'BBBB','0000'),
        ('linux',3,True,60,'DDD','000'),
        ('linux',4,False,60,'DDDD','0000'),
        ('linux',4,True,30,'DDDD','0000'),
        ('darwin',4,True,60,'DDDD','0000'),
    ]
    for platform,n,hd,fps,profile,expect in cases:
        files=[Path(temp)/f'{i}.mp4' for i in range(n)]
        dev=['training:'+str(p) for p in files]
        plans=['direct' if k=='D' else 'balanced' for k in profile]
        with patch('console.training_files',return_value=files), patch('console.resolve',return_value=plans), \
             patch('console.sys.platform',platform), patch('console.DEVICE',dev[0]), \
             patch('console.launch'), patch('console.threading.Thread'):
            try:
                c.start(fps,1,1,second=dev[1],third=dev[2],fourth=dev[3] if n==4 else None,
                        config={'fullHD':hd,'profile':'auto'})
                assert len(c.proc.commands)==n
                for cmd,flag,plan in zip(c.proc.commands,expect,plans):
                    assert cmd.count('-threads:V:0')==int(flag),cmd
                    assert cmd.count('-hwaccel')==int(platform=='darwin')
                    if flag=='1':
                        j=cmd.index('-threads:V:0')
                        assert cmd[j+1]=='2' and j<cmd.index('-i')
                    assert cmd[cmd.index('-c:v')+1]==('copy' if plan=='direct' else 'libx264')
            finally:
                c.stop()
    print('PASS 7 decoder scope checks')
