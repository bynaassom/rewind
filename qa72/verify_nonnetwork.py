import os,sys,json,ast,hashlib,subprocess as sp
from pathlib import Path
r=Path('/tmp/rewind-qa72');os.environ['REWIND_HOME']=str(r);sys.path.insert(0,str(r/'engine'));import console as c
scope=dict(c.__dict__);tree=ast.parse(Path('/tmp/rewind-qa71/engine/console.py').read_text());nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('capture','audio_anchors')];exec(compile(ast.Module(body=nodes,type_ignores=[]),'qa71','exec'),scope)
src=next(Path('/tmp/rewind-qa69/session/sessao/fight-buffer').iterdir());p=scope['capture']([src/f'{i:08}.ts' for i in (4,5,6)],30,network_audio=False)
x=json.loads((r/'results.json').read_text());other=x['nonnetwork']['file']
def h(p):return hashlib.sha256(sp.check_output(['ffmpeg','-v','error','-i',str(p),'-map','0:a','-ac','1','-ar','48000','-f','s16le','-'])).hexdigest()
assert h(p)==h(other)
for row in x.values():assert row['ids']==list(range(119,209)) and row['samples']==144000
assert len({row['packet_hash'] for row in x.values()})==1
assert x['valid']['first_burst']==[0,1535]
assert all(x[k]['first_burst'] is None for k in ('break','round','invalid_manifest','noaudio'))
assert x['noaudio']['peak']==0
(r/'verification.json').write_text(json.dumps(dict(nonnetwork_pcm_matches_qa71=True,all_cases_90_ids_119_to_208=True,encoded_video_identical=True,noaudio_silence=True),indent=2))
