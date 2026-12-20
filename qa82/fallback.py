exec(open('/tmp/rewind-qa82/check.py').read().split('res={};old=')[0])
from unittest.mock import patch
files=sorted(Path('/tmp/rewind-qa74/B').glob('*.ts'))
def pcm(p):return run(['ffmpeg','-v','error','-i',str(p),'-map','0:a','-f','s16le','-'])
with patch.object(c,'restarted_aac',return_value=False):a=c.capture(files,30,network_audio=True)
with patch.object(c,'late_audio',side_effect=StopIteration):b=c.capture(files,30,network_audio=True)
result={'stop_iteration_pcm_equal':pcm(a)==pcm(b),'stop_iteration_video_equal':video(a)==video(b)}
assert all(result.values())
(r/'fallback.json').write_text(json.dumps(result,indent=2))
import subprocess
with patch.object(c,'restarted_aac',side_effect=subprocess.TimeoutExpired('ffprobe',3)):z=c.capture(files,30,network_audio=True)
result.update(timeout_pcm_equal=pcm(a)==pcm(z),timeout_video_equal=video(a)==video(z))
assert all(result.values())
(r/'fallback.json').write_text(json.dumps(result,indent=2))
