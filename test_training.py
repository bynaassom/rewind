"""Short offline rehearsal through the same JSON commands as the Mac console."""
import hashlib, json, os, subprocess, sys, tempfile, time
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    files = [folder / 'Câmera A.mp4', folder / 'B.mkv']
    for path, source in zip(files, ['color=white:s=720x576:r=25:d=1,setsar=16/15',
                                    'color=blue:s=120x160:r=25:d=1']):
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                        source, '-c:v', 'libx264', str(path)], check=True)
    def hashes():
        return [hashlib.sha256(f.read_bytes()).digest() for f in files]
    original = hashes()
    with subprocess.Popen([sys.executable, '-B', 'engine/main.py'], text=True,
                          env=dict(os.environ, REWIND_HOME=tmp), stdin=-1, stdout=-1) as p:
        def send(op, **args):
            p.stdin.write(json.dumps(dict(op=op, **args)) + '\n')
            p.stdin.flush()
            return json.loads(p.stdout.readline())
        a, b = ['training:' + str(f) for f in files]
        config = dict(device=a, fps=30, fight=1, round=1)
        bad = folder / 'bad.mp4'
        bad.write_bytes(b'bad')
        for invalid in [a, '', 'training:' + str(bad), 'training:/missing.mp4']:
            assert 'error' in send('start', second=invalid, **config)
        assert 'error' not in send('start', second=b, **config)
        time.sleep(5)
        result = send('mark', size=3)
        assert len(result.get('clips', [])) == 2 and all(c['frames']==90 and c['name'].startswith('TREINO') for c in result['clips']), result
        def white_width(path, width, height):
            pixels = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(path),
                '-frames:v', '1', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
            assert len(pixels) == width * height
            start = width * (height // 2)
            return sum(x > 128 for x in pixels[start:start + width])
        session = folder / 'sessao'
        preview = session / 'fight-buffer' / result['current'] / 'input0.jpg'
        assert white_width(preview, 480, 270) == 360
        assert 'error' not in send('stop')
        widths = [white_width(session / Path(c['url']).name, 1280, 720) for c in result['clips']]
        assert sorted(widths) == [0, 960], widths
        assert hashes() == original
        print('Treino OK')
