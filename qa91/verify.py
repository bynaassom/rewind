"""Compare BAAB with pinned ABBA and separate kernel arrivals from readout."""
import json
import subprocess
from pathlib import Path

PIN = 'ee9d94893c02b067f5a688609e63bddde1b10d64'


def previous(file):
    return subprocess.check_output(['git','show',PIN+':qa90/'+file],text=True)


qa90 = {'__name__':'qa90'}
exec(compile(previous('verify.py'),'qa90/verify.py','exec'),qa90)


def gap(times, i):
    return round(times[i+1]-times[i],3)


def peak(ids, times):
    return max(range(ids.index(2),ids.index(180)),key=lambda i:gap(times,i))


def check(t, mode):
    reader = qa90['check'](t,mode)
    kernel = qa90['check'](dict(t,arrival_ms=t['kernel_ms']),mode)
    r,k = t['arrival_ms'], t['kernel_ms']
    assert all(0 <= y-x < 1000 for x,y in zip(k,r))
    return reader,kernel


def controls(t,mode):
    qa90['qa88']['controls'](t,1)
    k = t['kernel_ms']
    ids = t['ids']
    i = ids.index(40)
    changes = [
        dict(t,mode='other'),
        dict(t,kernel_ms=k[:-1]),
        dict(t,kernel_ms=k[::-1]),
        dict(t,kernel_ms=k[:i]+[float('nan')]+k[i+1:]),
        dict(t,kernel_ms=k[:i]+[t['arrival_ms'][i]+.001]+k[i+1:]),
        dict(t,kernel_ms=[k[0]-1001]+k[1:]),
        dict(t,stages_ms=dict(t['stages_ms'],ready=0)),
        dict(t,sender=dict(t['sender'],startupDelta=1)),
    ]
    for edit in changes:
        try:
            check(edit,mode)
        except AssertionError:
            continue
        raise AssertionError('corrupt input accepted')


def verify(row, reverse):
    assert row['base']=='fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
    assert row['speed']==1 and row['capture_ids_checked']==720 and len(row['trials'])==4
    order = ('early','standard','standard','early') if reverse else ('standard','early','early','standard')
    results = []
    for trial, mode in zip(row['trials'],order):
        ids,r = trial['ids'],trial['arrival_ms']
        i = peak(ids,r)
        if reverse:
            reader,kernel = check(trial,mode)
            controls(trial,mode)
            k = trial['kernel_ms']
            j = peak(ids,k)
            print(mode,reader,trial['sender'], 'ID1 count',ids.count(1))
            print('kernel ID1/ID2',kernel['opening'],kernel['motion'],
                  'max kernel gap after',ids[j],gap(k,j),
                  'max read gap after',ids[i],gap(r,i),'same kernel gap',gap(k,i),
                  'read lag at endpoints',round(r[i]-k[i],3),round(r[i+1]-k[i+1],3),
                  'max lag ID2..179',round(max(y-x for x,y,n in zip(k,r,ids) if 2<=n<180),3))
            reader['kernel_motion'] = kernel['motion']
        else:
            reader = qa90['check'](trial,mode)
            print(mode,'ID2',reader['motion'],'max read gap after',ids[i],gap(r,i))
        results.append(reader)
    fields = ['ready','firstCopy','written','motion']
    if reverse:
        fields.append('kernel_motion')
    for left,right in ((0,1),(3,2)):
        b,a = (left,right) if reverse else (right,left)
        print('early minus standard (ms)',{key:round(results[b][key]-results[a][key],3) for key in fields})


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('do not use -O')
    print('QA90 ABBA')
    verify(json.loads(previous('normal.json')),False)
    print('QA91 BAAB')
    verify(json.loads(Path(__file__).with_name('normal.json').read_text()),True)
    print('BAAB 4 x 180 markers OK, 56 negative controls OK')
