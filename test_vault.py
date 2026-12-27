from http.client import HTTPConnection
from threading import Thread
import unittest
from vault import Handler, HTTPServer, Path, json


class VaultTest(unittest.TestCase):
    def test_access(self):
        with HTTPServer(('127.0.0.1',0),Handler) as srv:
            srv.auth=b'Bearer test'
            srv.catalog=Path('voices.json')
            srv.peer='127.0.0.1'
            def get(path,auth='Bearer test'):
                t=Thread(target=srv.handle_request)
                t.start()
                conn=HTTPConnection(*srv.server_address,timeout=3)
                conn.request('GET',path,headers={'Authorization':auth})
                res=conn.getresponse()
                body=res.read()
                conn.close()
                t.join()
                return res.status,body
            self.assertEqual(get('/v1/voices','bad')[0],403)
            status,body=get('/v1/voices')
            self.assertEqual(status,200)
            self.assertEqual(set(json.loads(body)['voices'][0]),{'id','name'})
            self.assertEqual(json.loads(get('/v1/voices/chief')[1])['voice'],'Algenib')
            self.assertEqual(get('/v1/voices/../../token')[0],404)
            srv.peer='192.0.2.1'
            self.assertEqual(get('/v1/voices')[0],403)

if __name__=='__main__': unittest.main()
