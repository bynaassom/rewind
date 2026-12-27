"""macOS BAAB replication with independent kernel and reader timestamps."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

PIN = 'ee9d94893c02b067f5a688609e63bddde1b10d64'
source = subprocess.check_output(['git','show',PIN+':qa90/run.py'],text=True)
probe = {'__name__':'qa90'}
exec(compile(source,'qa90/run.py','exec'),probe)
change = probe['change']

# Darwin sys/socket.h: uint64_t, mach absolute ticks. Fail on missing controls
# or a timebase inconsistent with monotonic_ns, even before the first cue.
CLOCK = """
import ctypes, struct
SO_TIMESTAMP_MONOTONIC = 0x0800
SCM_TIMESTAMP_MONOTONIC = 0x04
lib = ctypes.CDLL(None)
lib.mach_absolute_time.restype = ctypes.c_uint64
ratio = (ctypes.c_uint32 * 2)()
assert lib.mach_timebase_info(ctypes.byref(ratio)) == 0
numer, denom = ratio
def as_ns(ticks):
    return ticks * numer // denom
lo = time.monotonic_ns()
assert lo <= as_ns(lib.mach_absolute_time()) <= time.monotonic_ns()

def stamped(sock):
    data, aux, flags, _ = sock.recvmsg(65536,128)
    read = time.monotonic_ns()
    assert not flags & (socket.MSG_CTRUNC | socket.MSG_TRUNC)
    ticks, = [struct.unpack('=Q', buf)[0] for level, kind, buf in aux
              if level == socket.SOL_SOCKET and kind == SCM_TIMESTAMP_MONOTONIC]
    at = as_ns(ticks)
    assert 0 <= read - at < 1_000_000_000
    return data, read / 1e9, at / 1e9

with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as test:
    test.setsockopt(socket.SOL_SOCKET, SO_TIMESTAMP_MONOTONIC, 1)
    test.bind(('127.0.0.1',0))
    test.settimeout(.5)
    before = time.monotonic()
    test.sendto(b'probe',test.getsockname())
    payload, read, at = stamped(test)
    assert payload == b'probe' and before <= at <= read
"""


def runner():
    src = probe['runner']()
    src = change(src,"('standard','early','early','standard')",
                      "('early','standard','standard','early')")
    src = change(src,'def receive(src,speed):',CLOCK+'\ndef receive(src,speed):')
    src = change(src,'sock.settimeout(.15)',
                 'sock.setsockopt(socket.SOL_SOCKET, SO_TIMESTAMP_MONOTONIC, 1)\n        sock.settimeout(.15)')
    src = change(src,'data=sock.recv(65536)','data,read,at=stamped(sock)')
    src = change(src,'times.append(time.monotonic())','times.append((read,at))')
    src = change(src,'for t in arrival])','''for t,_ in arrival],
                kernel_ms=[round((t-meta['request'])*1000,3) for _,t in arrival])''')
    return src


if __name__ == '__main__':
    if not __debug__ or sys.platform != 'darwin' or len(sys.argv)!=2:
        raise SystemExit('macOS, python3 -B qa91/run.py RUNTIME')
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        (path/'Trial.swift').write_text(probe['trial']())
        (path/'probe.py').write_text(source)
        (path/'mac.py').write_text(runner())
        subprocess.run([sys.executable,'-B',path/'mac.py',sys.argv[1]],check=True,
                       env=dict(os.environ, PYTHONOPTIMIZE=''))
