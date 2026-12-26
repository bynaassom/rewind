"""Additional deadline boundaries. Run like sync.py from a disposable checkout."""
from pathlib import Path
from types import SimpleNamespace

exec(Path(__file__).with_name('sync.py').read_text().split('with TemporaryDirectory() as tmp:')[0])
with TemporaryDirectory() as tmp:
    root = Path(tmp)
    os.environ['REWIND_HOME'] = tmp
    sys.path.insert(0,str(Path.cwd()/'engine'))
    import console as c
    files = fixture(root,'C',880)
    (files[0].parent/'fight.json').write_text('{"breaks":{},"gaps":[]}')
    detector = c.restarted_aac
    errors = []
    for mode in ('before_probe','before_rebuild','rebuild_timeout','probe_error'):
        def simulate(*args):
            if mode=='before_probe':
                clock.monotonic = lambda: args[1]+1
            if mode=='probe_error':
                raise sp.CalledProcessError(1,'ffprobe')
            result = detector(*args)
            if mode=='before_rebuild':
                assert result
                clock.monotonic = lambda: args[1]+1
            return result
        clock = SimpleNamespace(monotonic=time.monotonic)
        original = c.late_audio
        def rebuild(*args):
            if mode=='rebuild_timeout':
                raise sp.TimeoutExpired('ffmpeg',3)
            return original(*args)
        with patch.object(c,'time',clock), patch.object(c,'restarted_aac',simulate), patch.object(c,'late_audio',rebuild):
            (flash,tones,digest),_,_ = capture(files[5:],'normal',files[4])
        assert flash==list(range(0,300,30)) and len(tones)==10
        delta = [t-i*1000 for i,t in enumerate(tones)]
        print(mode,digest,delta)
        if mode!='probe_error' and max(map(abs,delta))>3:
            errors.append(mode)
    assert not errors,errors
