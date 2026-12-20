import os,subprocess as sp,time,signal,threading,select
os.environ.update(RW_NDI_GROUP='qa67'+str(os.getpid()),RW_NDI_ASYNC='0')
rd,wr=os.pipe()
tx=sp.Popen(['rw-ndi','--program','1080p60'],stdin=rd)
rx=p=None
size=1920*1080*4
def send(n):
    data=memoryview(bytes([n])*size)
    while data:data=data[os.write(wr,data):]
def receive():
    while True:
        d=rx.stdout.read(size)
        if len(d)!=size:return
        received.append(d[size//2])
try:
    send(0)
    src=next(n for n in sp.check_output(['rw-ndi'],text=True,timeout=5).splitlines() if 'REWIND PGM' in n)
    rx=sp.Popen(['rw-ndi',src,'1920x1080','60'],stdout=-1)
    received=[]
    t=threading.Thread(target=receive,daemon=True);t.start()
    time.sleep(2)
    for i in range(20):
        send(0);time.sleep(.025)
    assert received
    for j in range(3):
        tx.send_signal(signal.SIGSTOP)
        assert os.WIFSTOPPED(os.waitpid(tx.pid,os.WUNTRACED)[1])
        p=sp.Popen(['./check'],stdin=-1,stdout=wr,stderr=-1)
        assert select.select([rd],[],[],3)[0]
        p.stdin.write(b'blocked\n');p.stdin.flush()
        assert select.select([p.stderr],[],[],3)[0] and p.stderr.readline()==b'queued\n'
        time.sleep(.12)
        tx.send_signal(signal.SIGCONT)
        assert p.wait(timeout=4)==0
        assert p.stderr.readline()==b'3 complete\n'
        time.sleep(.12)
        for i in range(6):send(0);time.sleep(.022)
    time.sleep(.3)
    print('received',received)
    markers=[x for x in received if x>20]
    assert len(markers)==9 and all(abs(a-b)<10 for a,b in zip(markers,[48,160,224]*3)) and received[-1]<10
finally:
    tx.send_signal(signal.SIGCONT)
    for child in (p,rx,tx):
        if child and child.poll() is None:
            child.terminate()
            try:child.wait(timeout=2)
            except sp.TimeoutExpired:child.kill();child.wait()
