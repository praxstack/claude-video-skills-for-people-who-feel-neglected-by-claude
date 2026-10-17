import json, sys, os, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
D=os.path.dirname(os.path.abspath(__file__)); K=sys.argv[1]; OUT=sys.argv[2]; voice=sys.argv[3] if len(sys.argv)>3 else 'af_heart'
lines=json.load(open(os.path.join(D,'script.json')))
k=Kokoro(os.path.join(K,'kokoro-v1.0.onnx'),os.path.join(K,'voices-v1.0.bin'))
GAP=0.45; LEAD=0.6; t=LEAD; chunks=[np.zeros(int(24000*LEAD),dtype=np.float32)]; tl=[]
prev=None
for L in lines:
    s,sr=k.create(L['say'],voice=voice,speed=1.0,lang='en-us')
    s=np.asarray(s,dtype=np.float32)
    # extra pause at chapter boundaries
    gap = GAP + (0.6 if prev and prev!=L['chapter'] and prev.split(' ')[0]!=L['chapter'].split(' ')[0] else 0)
    if tl: chunks.append(np.zeros(int(24000*gap),dtype=np.float32)); t+=gap
    dur=len(s)/sr; tl.append(dict(id=L['id'],start=round(t,3),dur=round(dur,3),chapter=L['chapter'],text=L['cap'],say=L['say']))
    chunks.append(s); t+=dur; prev=L['chapter']
chunks.append(np.zeros(int(24000*1.5),dtype=np.float32)); t+=1.5
sf.write(os.path.join(OUT,'narration.wav'),np.concatenate(chunks),24000)
json.dump(tl,open(os.path.join(OUT,'timeline.json'),'w'),indent=1)
# the captions sidecar, as the delivered captions.srt: each caption for its line's length
ts=lambda x:'%02d:%02d:%02d,%03d'%(round(x*1000)//3600000,round(x*1000)//60000%60,round(x*1000)//1000%60,round(x*1000)%1000)
open(os.path.join(OUT,'captions.srt'),'w',encoding='utf-8').write(''.join(f"{i+1}\n{ts(x['start'])} --> {ts(x['start']+x['dur'])}\n{x['text']}\n\n" for i,x in enumerate(tl)))
# the scene takes every beat time from src/timing.ts, so write it too: a new voice or script retimes the film
T={x['id']:dict(start=x['start'],dur=x['dur'],end=round(x['start']+x['dur'],3),text=x['text'],chapter=x['chapter']) for x in tl}
open(os.path.join(D,'..','src','timing.ts'),'w',encoding='utf-8').write(
    '// Generated from voice/timeline.json (Kokoro narration). Seconds.\n'
    'export const T: Record<string,{start:number;dur:number;end:number;text:string;chapter:string}> = '
    + json.dumps(T,indent=1,ensure_ascii=False) + ';\nexport const TOTAL = ' + str(round(t,3)) + ';\n')
print('total',round(t,2))
