exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
src=Path(tmp)/'main.swift'
src.write_text("""import AVFoundation
let p=AVPlayer(url:URL(fileURLWithPath:CommandLine.arguments[1]))
p.isMuted=true
p.play()
let deadline=Date().addingTimeInterval(8)
while p.currentTime().seconds<2.95 && Date()<deadline {
 RunLoop.current.run(until:Date().addingTimeInterval(0.05))
}
print("AVPlayer",p.currentTime().seconds)
if !(p.currentTime().seconds>=2.95){exit(1)}
""")
subprocess.run(['swiftc',str(src),'-o',tmp+'/play'],check=True)
p=launch()
try:
 do('start',device='',second='',third='',fourth='',fps=60,fight=1,round=1)
 time.sleep(5)
 start=time.monotonic()
 r=do('mark',size=3)
 print('mark',time.monotonic()-start)
 assert len(r['clips'])==4 and all(x['frames']==180 for x in r['clips'])
 before=r['runs'][0]['seconds']
 subprocess.run([tmp+'/play',str(Path(tmp)/'sessao'/Path(r['clips'][0]['url']).name)],check=True,timeout=12)
 after=do('status')['runs'][0]['seconds']
 print('counter',before,after)
 assert after>=before+2
 do('stop')
finally:quit()
