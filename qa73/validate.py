from pathlib import Path
import tempfile,subprocess as sp,os
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp)
 sp.run(['tar','-xf','-','-C',tmp],input=sp.check_output(['git','-C','..','archive','8d76d0d','engine']),check=True)
 base=root/'main.py'
 base.write_bytes((root/'engine/console.py').read_bytes())
 sp.run(['git','apply',str(Path('candidate.patch').resolve())],cwd=tmp,check=True)
 test=Path('check.py').read_text().replace('/tmp/qa73-main.py',str(base)).replace('/tmp/rewind-qa73',tmp)
 a=test.index('  # Consume')
 b=test.index(' return real',a)
 test=test[:a]+"""  left=deadline-time.monotonic()
  assert 0<left<=3
  try:sp.run([sys.executable,'-c','import time;time.sleep(5)'],timeout=left)
  except sp.TimeoutExpired:
   assert time.monotonic()>=deadline
   print('Optional subprocess exceeded deadline')
   raise
  raise AssertionError('Expected timeout')
"""+test[b:]
 sp.run(['python3','-c',test],check=True)
 test=Path('../qa72/integrated.py').read_text().replace('/tmp/rewind-qa72/engine',str(root/'engine'))
 sp.run(['python3','-c',test],cwd='../qa72',check=True)
