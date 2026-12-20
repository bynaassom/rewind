import subprocess as sp, json,array
for name in ('control','candidate'):
 f=json.load(open(name+'-timings.json'))[0]['file']
 def read(*args):
  return sp.check_output(['ffmpeg','-v','error','-i',f,*args,'-'])
 v=read('-vf','scale=1:1','-pix_fmt','gray','-f','rawvideo')
 a=array.array('h',read('-ac','1','-ar','48000','-f','s16le'))
 bursts=[]
 for k,s in enumerate(a):
  if abs(s)<=500:continue
  if not bursts or k-bursts[-1][1]>480:bursts.append([k,k])
  else:bursts[-1][1]=k
 print(name,len(v),[i for i,x in enumerate(v) if x>180],bursts)
