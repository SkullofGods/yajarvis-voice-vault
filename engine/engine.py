"""Local Russian speech worker. No network sockets except the private Unix socket."""
import gc
import json
import re
import socketserver
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from piper.voice import PiperConfig, PiperVoice, SynthesisConfig

SOCKET = Path('/run/yajarvis-tts/engine.sock')
BASE = {'pudge': 'dmitri', 'windranger': 'irina'}
WINDOW = np.hanning(1025)[:-1].astype(np.float32)


def session(name):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    opts.enable_cpu_mem_arena = False
    opts.enable_mem_pattern = False
    opts.log_severity_level = 3
    return ort.InferenceSession(name+'.onnx', opts, providers=['CPUExecutionProvider'])


def spectrum(x):
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x,384,mode='reflect'),1024)[::256]
    z = np.fft.rfft(frames * WINDOW)
    return np.sqrt(z.real**2 + z.imag**2 + 1e-6).astype(np.float32)[None,:,:]


class Engine:
    def __init__(self):
        self.encoder = session('tone_extract')
        self.targets = {}
        for hero in BASE:
            raw = np.fromfile(hero+'.raw',dtype='<i2').astype(np.float32)/32768
            chunks = [raw[i:i+110250] for i in range(0,len(raw)-66150,110250)]
            self.targets[hero] = np.mean([self.embedding(spectrum(x)) for x in chunks],axis=0)
        self.converter = session('tone_color')
        self.current = self.piper = None

    def embedding(self, spec):
        return self.encoder.run(None,{'input':spec})[0].reshape(1,256,1)

    def speak(self, hero, text):
        if hero not in BASE or not 0 < len(text) <= 240:
            raise ValueError('Bad request')
        if self.current != hero:
            self.piper = self.current = None
            gc.collect()
            name = BASE[hero]
            config = PiperConfig.from_dict(json.loads(Path(name+'.onnx.json').read_text()))
            if config.sample_rate != 22050:
                raise ValueError('Unexpected sample rate')
            self.piper = PiperVoice(session=session(name),config=config)
            self.current = hero
        cfg = SynthesisConfig(length_scale=1.02 if hero=='pudge' else 0.97)
        text = re.sub(r'[\[\]<>]', ' ', text)
        parts = []
        samples = 0
        for chunk in self.piper.synthesize(text, syn_config=cfg):
            samples += len(chunk.audio_float_array)
            if samples > 22050*22:
                raise ValueError('Too long')
            parts.append(chunk.audio_float_array)
        signal = np.concatenate(parts)
        if len(signal)<512:
            raise ValueError('No speech')
        spec = spectrum(signal)
        src = self.embedding(spec)
        target = self.targets[hero]
        output = []
        # Bound intermediate activation size on small VPSs. Trim overlap at seams.
        for i in range(0,spec.shape[1],320):
            start=max(i-16,0)
            block = spec[:,start:i+336,:]
            audio = self.converter.run(None,{
                'audio':block.transpose(0,2,1).copy(), 'audio_length':np.array([block.shape[1]],np.int64),
                'src_tone':src, 'dest_tone':target, 'tau':np.array([0.3],np.float32)})[0].ravel()
            output.append(audio[(i-start)*256:(i-start+320)*256])
        y = np.concatenate(output)
        peak = np.max(np.abs(y))
        if not np.isfinite(peak) or peak<0.001:
            raise ValueError('Invalid output')
        rate = 22050 * (0.91 if hero=='pudge' else 1.04)
        y = np.interp(np.arange(0,len(y),rate/24000),np.arange(len(y)),y)
        return (y*(29000/peak)).astype('<i2').tobytes()


class Request(socketserver.StreamRequestHandler):
    timeout = 3

    def handle(self):
        try:
            req = json.loads(self.rfile.readline(4096))
            start = time.monotonic()
            pcm = self.server.engine.speak(req['hero'],req['text'])
            print('Generated %.2fs in %.2fs' % (len(pcm)/48000,time.monotonic()-start))
            self.wfile.write(pcm)
        except Exception as exc:
            print('Synthesis failed:',type(exc).__name__)


if __name__=='__main__':
    model = Engine()
    SOCKET.unlink(missing_ok=True)
    with socketserver.UnixStreamServer(str(SOCKET), Request) as server:
        server.engine = model
        print('Ready')
        server.serve_forever()
