from pathlib import Path
import subprocess as sp,shutil,sys,os
root=Path('REWIND.app/Contents/Resources/runtime')
lib=root/'lib'
lib.mkdir(parents=True,exist_ok=True)
seen={}
def copy(src,dst):
 src=Path(src).resolve()
 if src in seen:
  assert seen[src]==dst
  return
 seen[src]=dst
 shutil.copyfile(src,dst)
 dst.chmod(0o755)
 opts=[]
 deps=sp.check_output(['otool','-L',src],text=True).splitlines()[1:]
 for line in deps:
  dep=line.strip().split(' (compatibility')[0]
  if dep.startswith(('/usr/lib/','/System/')):continue
  assert dep.startswith('/opt/homebrew/'),dep
  if Path(dep).resolve()==src:
   opts+=['-id','@loader_path/'+dst.name];continue
  out=lib/Path(dep).name
  copy(dep,out)
  opts+=['-change',dep,'@loader_path/'+os.path.relpath(out,dst.parent)]
 if opts:sp.run(['install_name_tool',*opts,dst],check=True)
 sp.run(['codesign','--force','-s','-',dst],check=True)
prefix=Path(sys.base_prefix)
ver='python%d.%d'%sys.version_info[:2]
src=prefix/'lib'/ver
shutil.copytree(src,lib/ver,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','site-packages','test','tests','*.so','*.a','config-*','idlelib','tkinter','ensurepip','turtledemo'))
for f in (src/'lib-dynload').glob('*.so'):
 if f.name.startswith(('_tkinter','_curses','_dbm','_gdbm','_test','_ctypes_test','readline')):continue
 copy(f,lib/ver/'lib-dynload'/f.name)
copy(prefix/'Resources/Python.app/Contents/MacOS/Python',root/'python3')
for name in ['ffmpeg','ffprobe']:copy('/opt/homebrew/bin/'+name,root/name)
print(len(seen),'binaries')
srt=os.getenv('SRT_BIN')
if srt:
 copy(srt,root/'srt-live-transmit')
