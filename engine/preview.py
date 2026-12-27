import json
import socket
import time
import wave
from pathlib import Path

for hero,text in [('pudge','Привет! Я Джарвис. Так звучит мой голос.'),
                  ('windranger','Привет! Я Джарвис. Так звучит мой голос.'),
                  ('windranger','Готово, свет включён.'),('pudge','Готово, свет включён.')]:
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(45)
        s.connect('/run/yajarvis-tts/engine.sock')
        start=time.monotonic()
        s.sendall(json.dumps(dict(hero=hero,text=text)).encode()+b'\n')
        pcm=s.makefile('rb').read()
        if not pcm: raise RuntimeError('No output')
        print(hero,'generated',round(len(pcm)/48000,2),'s in',round(time.monotonic()-start,2),'s',flush=True)
        if text.startswith('Привет'):
            with wave.open(str(Path('/opt/yajarvis-tts')/(hero+'.wav')),'wb') as f:
                f.setparams((1,2,24000,0,'NONE','')); f.writeframes(pcm)
