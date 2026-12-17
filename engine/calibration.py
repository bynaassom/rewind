"""Calibração por uma transição clara comum durante a preparação."""
import subprocess

def transition(values):
    scores=[min(values[i:i+3])-max(values[i-3:i]) for i in range(3,len(values)-2)]
    peak=max(scores,default=0)
    if peak<30:
        raise ValueError('Sem transição clara. Mostre um cartão branco de uma vez em todas as câmeras.')
    k=scores.index(peak)
    if any(s>=max(20,peak*.55) for i,s in enumerate(scores) if abs(i-k)>4):
        raise ValueError('Várias transições. Repita com uma única mudança de luz.')
    return k+3

def measure(buffer):
    key=buffer.current
    if not key:raise ValueError('Inicie a captura primeiro')
    run,_,end,files=buffer.window(key,None,5)
    n=run.get('cameras',1)
    if n<2:raise ValueError('Selecione pelo menos duas câmeras')
    fps=run['fps']
    marks=[]
    for prefix in ['','B','C','D'][:n]:
        levels=[]
        for f in files:
            raw=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-threads','2','-i',str(f.with_name(prefix+f.name)),'-an','-vf','scale=8:8:flags=area,format=gray','-fps_mode','passthrough','-f','rawvideo','-'],timeout=6)
            if len(raw)!=64*fps:raise ValueError('Segmento incompleto. Repita a calibração.')
            levels.extend(sum(raw[i:i+64])/64 for i in range(0,len(raw),64))
        marks.append(transition(levels))
    if max(marks)-min(marks)>fps//2:raise ValueError('Diferença acima de meio segundo. Verifique as entradas.')
    return [x-marks[0] for x in marks]
