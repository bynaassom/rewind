"""Real FFmpeg checks of the portable montage path. No cameras or network."""
import json,subprocess as sp,tempfile,sys
from pathlib import Path
exe=Path(sys.argv[1] if len(sys.argv)>1 else 'replay-core/target/release/rwnd').resolve()
def run(*args):
    r=sp.run(list(map(str,args)),stdout=sp.PIPE,timeout=30)
    assert r.returncode==0,r.stdout[:500]
    return r.stdout
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp).resolve()
    clips=[]
    for rate in [30,60]:
        clip=root/f'Ângulo {rate} & teste.mp4'
        run('ffmpeg','-v','error','-f','lavfi','-i',f'color=white:s=160x90:r={rate}:d=16','-threads',1,'-c:v','libx264',clip)
        clips.append(clip)
    a,b=clips
    for h,dip,items in [(720,6,[(a,5500,5,50),(b,10000,10,100)]),(1080,12,[(b,5000,5,100),(a,5000,5,100)]),(720,0,[(a,15000,15,25)])]:
        before=set(root.glob('*-REWIND-*.mp4'))
        run(exe,'--montagem-cli',h,dip,*(v for item in items for v in item))
        out,=set(root.glob('*-REWIND-*.mp4'))-before
        streams=json.loads(run('ffprobe','-v','error','-show_streams','-of','json',out))['streams']
        s,=streams
        frames=sum(c[2]*6000//c[3] for c in items)
        assert s['height']==h and s['width']==h*16//9 and int(s['nb_frames'])==frames and s['avg_frame_rate']=='60/1',s
        if dip:
            cut=frames//2
            values=run('ffmpeg','-v','error','-threads',1,'-ss',str((cut-dip)/60),'-i',out,'-frames:v',2*dip+1,'-vf','crop=2:2,scale=1:1,format=gray','-f','rawvideo','-')
            assert len(values)==2*dip+1 and all(abs(y-255*abs(i-dip)/dip)<7 for i,y in enumerate(values)),list(values)
        print(h,dip,frames,'OK',flush=True)
    for end in [4900,21000]:
        assert sp.run([exe,'--montagem-cli','720','0',a,str(end),'5','100'],timeout=10).returncode!=0
    assert len(list(root.glob('*-REWIND-*.mp4')))==3 and not list(root.glob('*.part.mp4'))
