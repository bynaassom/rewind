import ctypes as c,time,sys,resource
w,h,fps=(1920,1080,60) if "hd" in sys.argv[1] else (1280,720,30)
root='/Applications/OBS.app/Contents/'
o=c.CDLL(root+'Frameworks/libobs.framework/libobs',mode=c.RTLD_GLOBAL)
P,S,B,I=c.c_void_p,c.c_char_p,c.c_bool,c.c_int
def call(name,r,args,*a):
 f=getattr(o,'obs_'+name);f.argtypes=args;f.restype=r;return f(*a)
assert call('startup',B,[S,S,P],b'en-US',None,None)
class Info(c.Structure):
 _fields_=[('lib',S)]+[(x,I) for x in 'abcdefgi']+[('convert',B)]+[(x,I) for x in 'jkl']
v=Info((root+'Frameworks/libobs-opengl.dylib').encode(),fps,1,w,h,w,h,7,0,False,0,0,0)
call('add_data_path',None,[S],(root+'Frameworks/libobs.framework/Resources/').encode())
assert call('reset_video',I,[P],c.byref(v))==0
m=P()
p=(root+'PlugIns/obs-ffmpeg.plugin/Contents/').encode()
assert call('open_module',I,[P,S,S],c.byref(m),p+b'MacOS/obs-ffmpeg',p+b'Resources')==0
assert call('init_module',B,[P],m)
opt='fpsprobesize=0'+(' thread_type=slice' if 'slice' in sys.argv[1] else '')
if 'small' in sys.argv[1]:opt+=' probesize=32 analyzeduration=1'
if 'low' in sys.argv[1]:opt+=' flags=low_delay'
if 'one' in sys.argv[1]:opt+=' threads=1'
d=call('data_create_from_json',P,[S],b'{"ffmpeg_options":"'+opt.encode()+b'","is_local_file":false,"input":"udp://127.0.0.1:19737","input_format":"mpegts","restart_on_activate":false}')
s=call('source_create_private',P,[S,S,P],b'ffmpeg_source',b'REWIND',d)
assert s
call('data_release',None,[P],d)
call('set_output_source',None,[I,P],0,s)
print('DEFAULT',call('source_async_unbuffered',B,[P],s),flush=True)
if 'fast' in sys.argv[1]:call('source_set_async_unbuffered',None,[P,B],s,True)
images=[]
@c.CFUNCTYPE(None,P,c.POINTER(P))
def cb(_,frame):
 if frame[0]:
  stride=c.cast(frame,c.POINTER(c.c_uint32))[16]
  if w<=stride<=w*4:
   if len(images)%30==0: print("stride",stride,list(c.string_at(frame[0]+stride*(h//2),stride)[::stride//16]),flush=True)
   images.append((time.time(),sum((x>128)<<j for j,x in enumerate(c.string_at(frame[0]+stride*(h//2),stride)[stride//32::stride//16]))))
call('add_raw_video_callback',None,[P,P,P],None,cb,None)
print('ready',flush=True)
for i in range(29):
 time.sleep(.5)
 print('read',call('source_async_unbuffered',B,[P],s),round(time.monotonic(),2),len(images),len(set(x[1] for x in images)),call('source_get_width',I,[P],s),flush=True)
call('remove_raw_video_callback',None,[P,P],cb,None)
import json
json.dump(images,open(sys.argv[1]+'.json','w'))
call('set_output_source',None,[I,P],0,None)
call('source_release',None,[P],s)
call('shutdown',None,[])
