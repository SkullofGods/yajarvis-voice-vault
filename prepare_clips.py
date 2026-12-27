"""Prepare selected spoken lines for personal playback. Requires miniaudio."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys, wave
from urllib.request import urlopen
import miniaudio

BASE='https://huggingface.co/datasets/Sqls1/dota2-sounds/resolve/fd9099d095fa9c534ed512bba7e5734eb1a8cfd0/sounds/vo/'
LINES={'pudge':'pud_spawn','invoker':'invo_spawn','treant':'treant_spawn','axe':'axe_spawn',
       'windrunner':'wind_spawn','juggernaut':'jug_spawn','crystalmaiden':'cm_spawn',
       'nevermore':'nev_spawn','rubick':'rubick_spawn','lina':'lina_spawn',
       'antimage':'anti_spawn','hoodwink':'hoodwink_move','vengefulspirit':'imperia_spawn'}

def get(hero):
    for number in ('01','02'):
        try:
            with urlopen(BASE+hero+'/'+LINES[hero]+'_'+number+'.mp3',timeout=20) as f:
                raw=f.read(512000)
            audio=miniaudio.decode(raw,output_format=miniaudio.SampleFormat.SIGNED16,nchannels=1,sample_rate=24000)
            pcm=audio.samples.tobytes()
            if not 5000<len(pcm)<700000 or max(audio.samples)<100: raise ValueError('Invalid audio')
            (out/(hero+'.pcm')).write_bytes(pcm)
            with wave.open(str(out/(hero+'.wav')),'wb') as w:
                w.setparams((1,2,24000,0,'NONE','')); w.writeframes(pcm)
            print(hero,number,round(len(pcm)/48000,2),'s',flush=True)
            return True
        except Exception as e:
            print(hero,type(e).__name__,getattr(e,'code',''),flush=True)
    return False

if __name__=='__main__':
    out=Path(sys.argv[1]); out.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(3) as pool:
        results=list(pool.map(get,LINES))
    raise SystemExit(not all(results))
