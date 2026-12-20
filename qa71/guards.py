from pathlib import Path
import json,sys,os,shutil,hashlib,subprocess as sp
r=Path('/tmp/rewind-qa71');os.environ['REWIND_HOME']=str(r);sys.path.insert(0,str(r/'engine'));import console as c
src=next(Path('/tmp/rewind-qa69/session/sessao/fight-buffer').iterdir());d=r/'invalid-session';d.mkdir(exist_ok=True)
for i in (4,5):shutil.copyfile(src/f'{i:08}.ts',d/f'{i:08}.ts')
shutil.copyfile(src/'fight.json',d/'fight.json');(d/'00000003.ts').write_bytes(b'not a media file')
p=c.capture([d/'00000004.ts',d/'00000005.ts'],30,network_audio=True,previous=d/'00000003.ts')
def packet_hashes(p):return json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_packets','-show_data_hash','sha256','-show_entries','packet=data_hash','-of','json',str(p)]))['packets']
rows=json.loads((r/'results.json').read_text());assert packet_hashes(rows['none']['file'])==packet_hashes(rows['margin']['file'])
raw=sp.check_output(['ffmpeg','-v','error','-i',str(p),'-map','0:a','-ac','1','-ar','48000','-f','s16le','-']);assert hashlib.sha256(raw).hexdigest()==rows['none']['audio_sha']
(r/'guards.json').write_text(json.dumps(dict(corrupt_margin_fallback=True,encoded_video_packets_identical=True),indent=2))
