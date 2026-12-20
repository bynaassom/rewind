import json,subprocess as sp,array
r=json.load(open('results.json'))
def decode(name,*args):
 return sp.check_output(['ffmpeg','-v','error','-i',r[name]['file'],*args,'-'])
def frames(name):
 return decode(name,'-map','0:v','-pix_fmt','yuv420p','-f','framehash')
def pcm(name):
 return array.array('h',decode(name,'-ac','1','-ar','48000','-f','s16le'))
def hashes(name):return [x.split(b',')[-1] for x in frames(name).splitlines() if not x.startswith(b'#')]
cut=hashes('cut')
margin=hashes('margin')
assert len(cut)==60 and len(margin)==2*len(cut)
assert cut==margin[len(cut)//2:3*len(cut)//2]
print('60 identical decoded frames')
for name,start in [('cut',0),('margin',48000)]:
 a=pcm(name)[start:start+96000]
 assert len(a)==96000
 bursts=[]
 for i,x in enumerate(a):
  if abs(x)<=500:continue
  if not bursts or i-bursts[-1][1]>480:bursts.append([i,i])
  else:bursts[-1][1]=i
 print(name,bursts)
