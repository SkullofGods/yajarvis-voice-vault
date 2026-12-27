"""Private voice directory and optional local speech synthesis."""
import hmac
import base64
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = Path('/opt/yajarvis-voices')
WORKER = '/run/yajarvis-tts/engine.sock'


def read_catalog(path):
    if path.is_symlink() or path.stat().st_size > 262144:
        raise ValueError('Invalid catalog')
    rows = json.loads(path.read_text(encoding='utf-8-sig'))['voices']
    if not isinstance(rows, list) or len(rows) > 200:
        raise ValueError('Expected up to 200 voices')
    index = {}
    for row in rows:
        key, name, voice, style = (row[k] for k in ('id', 'name', 'voice', 'style'))
        if not re.fullmatch('[a-z0-9-]{1,48}', key) or key in index:
            raise ValueError('Invalid or duplicate id')
        if not re.fullmatch('[A-Za-z]{1,40}', voice) or not isinstance(name,str) or not 0 < len(name) <= 80:
            raise ValueError('Invalid voice or name')
        if not isinstance(style,str) or len(style)>500:
            raise ValueError('Invalid style')
        index[key] = dict(id=key,name=name,voice=voice,style=style)
    return index


class Handler(BaseHTTPRequestHandler):
    timeout = 4

    def log_message(self, *args):
        pass

    def authorized(self):
        auth = self.headers.get('Authorization', '').encode('utf-8')
        return self.client_address[0] == self.server.peer and hmac.compare_digest(auth, self.server.auth)

    def do_POST(self):
        if not self.authorized():
            return self.send_error(403)
        if self.path != '/v1/voices/speak':
            return self.send_error(404)
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=2048:
                return self.send_error(413)
            request=json.loads(self.rfile.read(length))
            hero,text=request['hero'],request['text']
            if hero not in ('pudge','windranger') or not isinstance(text,str) or not 0<len(text.strip())<=240:
                return self.send_error(400)
        except (KeyError,TypeError,ValueError):
            return self.send_error(400)
        try:
            with socket.socket(socket.AF_UNIX) as worker:
                worker.settimeout(19)
                worker.connect(WORKER)
                worker.sendall(json.dumps(dict(hero=hero,text=text)).encode()+b'\n')
                with worker.makefile('rb') as output:
                    pcm=output.read(1250001)
        except OSError:
            return self.send_error(503)
        if not pcm or len(pcm)%2 or len(pcm)>1250000:
            return self.send_error(502)
        self.send_response(200)
        self.send_header('Content-Type','application/octet-stream')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(pcm)))
        self.end_headers()
        self.wfile.write(pcm)

    def do_GET(self):
        if not self.authorized():
            return self.send_error(403)
        try:
            index = read_catalog(self.server.catalog)
        except (OSError, ValueError, TypeError, KeyError):
            return self.send_error(503)
        folder=self.server.catalog.parent.parent/'samples'/'dota2'
        clip=re.fullmatch('/v1/voices/clip/([a-z]{2,32})',self.path)
        if clip:
            file=folder/(clip[1]+'.pcm')
            if file.is_symlink() or not file.is_file() or not 0<file.stat().st_size<700000:
                return self.send_error(404)
            obj={'audio':base64.b64encode(file.read_bytes()).decode('ascii'),'rate':24000}
        elif self.path == '/v1/voices':
            obj = {'voices': [dict(id=k,name=v['name']) for k,v in index.items()],
                   'clip_count':sum(1 for f in folder.glob('*.pcm') if f.is_file() and not f.is_symlink())}
        elif self.path.startswith('/v1/voices/') and self.path[11:] in index:
            obj = index[self.path[11:]]
        else:
            return self.send_error(404)
        body = json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    address, peer = [ipaddress.IPv4Address(os.environ[x]) for x in ('BIND_IP','PEER_IP')]
    for ip in (address,peer):
        if not any(ip in ipaddress.ip_network(net) for net in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
            raise ValueError('Private IPv4 required')
    token = (ROOT/'token').read_text().strip()
    if not re.fullmatch('[a-f0-9]{64}',token):
        raise ValueError('Invalid token')
    with HTTPServer((str(address),18765), Handler, bind_and_activate=False) as server:
        server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, os.environ['WG_DEVICE'].encode()+b'\0')
        server.server_bind()
        server.server_activate()
        server.peer=str(peer)
        server.auth=('Bearer '+token).encode()
        server.catalog=ROOT/'catalog/voices.json'
        read_catalog(server.catalog)
        server.serve_forever()
