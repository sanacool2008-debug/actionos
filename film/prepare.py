"""Build the 125-second soundtrack, slide timings and captions. Requires ffmpeg."""
import json, subprocess, wave, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

def run(*args):
    subprocess.run(['ffmpeg','-v','error','-y',*map(str,args)],check=True)

def stamp(t):
    m,s=divmod(round(t*1000),60000)
    return f'00:{m:02}:{s//1000:02},{s%1000:03}'

tmp=Path('tmp')
tmp.mkdir(exist_ok=True)
lines=Path('script.txt').read_text('utf8').replace('Action O S','ActionOS').replace('Uno Q','UNO Q').splitlines()
scenes=[]
subs=[]
now=.55
for i,txt in enumerate(lines):
    with wave.open(f'public/v{i}.wav') as f:
        dur=f.getnframes()/f.getframerate()
    scene={'start':round(now-.23,3) if i else 0,'voice':round(now,3),'dur':round(dur,3),'lines':[]}
    scenes.append(scene)
    chunks=[]
    for part in re.split(r'(?<=[.?”]) ',txt):
        if chunks and len(chunks[-1])+len(part)<53:
            chunks[-1]+=' '+part
        else:
            chunks.append(part)
    chunks=[piece for c in chunks for piece in (c.replace(' and ', '|and ',1).replace(' I built','|I built').split('|') if len(c)>62 else [c])]
    at=now
    for part in chunks:
        until=at+dur*(len(part)+1)/(len(txt)+1)
        subs.append(f'{len(subs)+1}\n{stamp(at)} --> {stamp(until)}\n{part}\n')
        scene['lines'].append([round(at,3),round(until,3),part])
        at=until
    now+=dur+.405
print('Voice ends',now-.405)
assert now<124
Path('scenes.json').write_text(json.dumps(scenes,ensure_ascii=False),'utf8')
Path('ActionOS.srt').write_text('\n'.join(subs),'utf8')
def normalize(i):
    run('-i',f'public/v{i}.wav','-af','highpass=f=68,loudnorm=I=-16:TP=-2:LRA=7','-ar',48000,'-ac',1,tmp/f'n{i}.wav')
with ThreadPoolExecutor(4) as pool:
    list(pool.map(normalize,range(len(lines))))
inputs=[]
filters=[]
for i,s in enumerate(scenes):
    inputs.extend(['-i',tmp/f'n{i}.wav'])
    filters.append(f"[{i}:a]adelay={round(s['voice']*1000)}:all=1[n{i}]")
filters.append(''.join(f'[n{i}]' for i in range(len(lines)))+f'amix=inputs={len(lines)}:normalize=0,apad=whole_dur=125,pan=stereo|c0=c0|c1=c0[vox]')
run(*inputs,'-filter_complex',';'.join(filters),'-map','[vox]',tmp/'vox.wav')
run('-i',next(Path('.').glob('music-*.wav')),'-af','loudnorm=I=-29:LRA=8:TP=-7,afade=t=out:st=122.7:d=2.3','-ar',48000,tmp/'bed.wav')
run('-i',tmp/'vox.wav','-i',tmp/'bed.wav','-filter_complex','amix=inputs=2:normalize=0,alimiter=limit=0.91:level=false:latency=1','-t',125,'-c:a','aac','-b:a','224k','public/mix.m4a')
