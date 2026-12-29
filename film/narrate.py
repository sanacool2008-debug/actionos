"""Run from film/ to regenerate missing lines with the project's Sarvam voice."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import httpx,base64,wave,os
from dotenv import dotenv_values
key=os.getenv('SARVAM_API_KEY') or dotenv_values('../backend/.env').get('SARVAM_API_KEY')
def line(pair):
    n,txt=pair
    path=Path(f'public/v{n}.wav')
    if not path.exists():
        r=httpx.post('https://api.sarvam.ai/text-to-speech',headers={'api-subscription-key':key},
            json=dict(text=txt, target_language_code='en-IN',model='bulbul:v4-flash',
                      speaker='aparna_en_companion',pace=1.04,speech_sample_rate=24000,
                      output_audio_codec='wav'),timeout=60)
        r.raise_for_status()
        path.write_bytes(base64.b64decode(r.json()['audios'][0]))
    with wave.open(str(path)) as f:
        return round(f.getnframes()/f.getframerate(),2)
lines=Path('script.txt').read_text('utf8').splitlines()
lines[12]=lines[12].replace("Arduino Uno Q","Ardweeno Oono Queue")
line((0,lines[0]))
with ThreadPoolExecutor(2) as pool:
    d=list(pool.map(line,enumerate(lines)))
print(d,sum(d))
