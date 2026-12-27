"""Switch clips between two standard cues. Reverse the order in a fresh process."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PIN = '6e11016b7b0428cc053194d0045eedbe21ef6f9a'
source = subprocess.check_output(['git', 'show', PIN + ':qa92/run.py'], text=True)
qa92 = {'__name__': 'qa92'}
exec(compile(source, 'qa92/run.py', 'exec'), qa92)
change = qa92['change']
instrument = qa92['instrument']


def trial():
    src = qa92['trial']()
    clip, = [line for line in src.splitlines() if 'let clip =' in line]
    src = change(src, clip + '\n', '')
    src = change(src, '  for _ in 0..<2 {', '''  precondition(args.count == 7 && args[1] != args[6])
  for file in [args[1], args[6]] {
''' + change(clip, 'args[1]', 'file'))
    return change(src, '["planStart":planStart', '["file":file,"planStart":planStart')


def runner():
    src = qa92['runner']()
    src = change(src, 'src.name,rt/', 'src[0].name,rt/')
    src = change(src, 'meta,mode])', 'meta,mode,src[1].name])')
    src = change(src, "return dict(mode=m['mode']", "return dict(file=m['file'],mode=m['mode']")
    start = src.index('    # Same bytes')
    end = src.index('    speed=1', start)
    src = src[:start] + """    # Same codec settings, different material. Bit 8 identifies Y on the wire.
    x = shutil.copyfile(a,c.DATA/'X.mp4')
    y = c.DATA/'Y.mp4'
    alt = bars.replace('d=3,drawbox', 'd=3,hflip,drawbox')
    alt += ',drawbox=x=960:y=500:w=120:h=80:c=white:t=fill'
    ff('-f','lavfi','-i',alt,'-c:v','libx264','-threads','2','-preset','ultrafast','-g','30','-bf','0',y)
    assert decode(x)==list(range(1,181))
    assert decode(y)==list(range(257,437))
""" + src[end:]
    src = change(src, "for mode in ('standard','standard'):", """mode='standard'
        for clip in ((x,y),(y,x)):""")
    return change(src, '            end=c.buffer.length(key)',
                  """            assert [m['file'] for m in sample[1]] == [p.name for p in clip]
            end=c.buffer.length(key)""")


if __name__ == '__main__':
    if not __debug__ or sys.platform != 'darwin' or len(sys.argv) != 2:
        raise SystemExit('macOS, python3 -B qa93/run.py RUNTIME')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path/'Trial.swift').write_text(trial())
        (path/'probe.py').write_bytes(Path(__file__).read_bytes())
        (path/'mac.py').write_text(runner())
        subprocess.run([sys.executable, '-B', path/'mac.py', sys.argv[1]], check=True,
                       env=dict(os.environ, PYTHONOPTIMIZE=''))
