import subprocess as sp,threading,shutil

def check_inputs(devices):
    for prefix,helper in (("ndi:","rw-ndi"),("srt:","srt-live-transmit")):
        if any(d.startswith(prefix) for d in devices) and not shutil.which(helper):
            raise ValueError(f"Recompile o REWIND com suporte a {prefix[:-1].upper()}")


def launch(command,**kw):
    marker=next((x for x in command if x.startswith(('srt://','ndi:'))),None)
    if not marker:return sp.Popen(command,**kw)
    if marker.startswith('ndi:'):
        args=['rw-ndi',marker[4:],command[command.index('-video_size')+1],command[command.index('-framerate')+1]]
    else:args=['srt-live-transmit','-q','-a:no','-t:12','-tm:1',marker,'file://con']
    try:
        src=sp.Popen(args,stdout=sp.PIPE,stderr=sp.DEVNULL)
    except FileNotFoundError as exc:
        feature='NDI' if marker.startswith('ndi:') else 'SRT'
        raise ValueError(f'Recompile o REWIND com suporte a {feature}') from exc
    def cleanup():
        if src.poll() is None: src.terminate()
        try:src.wait(timeout=1)
        except sp.TimeoutExpired:src.kill();src.wait()
    try:
        child=sp.Popen(['pipe:0' if x==marker else x for x in command],stdin=src.stdout,**kw)
    except Exception:
        cleanup();raise
    finally:src.stdout.close()
    def watch():
        child.wait()
        cleanup()
    threading.Thread(target=watch).start()
    return child
