import ssl
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from scripts import app_health, system_health
from app import server


class TestSystem(unittest.TestCase):
    def test_cpu(self):
        self.assertEqual(system_health.cpu_percent((100, 40), (200, 60)), 80)
    def test_invalid_cpu(self):
        with self.assertRaises(ValueError):
            system_health.cpu_percent((100, 40), (100, 40))
    def test_cpu_guest_not_double_counted(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p/'stat').write_text('cpu 10 20 30 40 5 6 7 8 9 10\n')
            self.assertEqual(system_health.cpu_snapshot(p), (126, 45))
    def test_memory(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p/'meminfo').write_text('MemTotal: 1000 kB\nMemAvailable: 250 kB\n')
            self.assertEqual(system_health.memory_percent(p), 75)
    def test_processes(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            for pid, state in [(1,'R'),(2,'S'),(3,'Z')]:
                (p/str(pid)).mkdir()
                (p/str(pid)/'stat').write_text(f'{pid} (name with ) space) {state} 0')
            self.assertEqual(system_health.process_counts(p), (3, 1, 1))
    def test_threshold(self):
        self.assertEqual(system_health.alerts({'cpu':80}, {'cpu':80}), [])
        self.assertEqual(len(system_health.alerts({'cpu':81,'memory':99}, {'cpu':80,'memory':80})), 2)


class StatusHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/slow':
            time.sleep(0.35)
            self.send_response(200)
            self.end_headers()
            return
        code = int(self.path.strip('/'))
        self.send_response(code)
        if code == 302:
            self.send_header('Location', '/200')
        self.end_headers()
        if code != 204:
            self.wfile.write(b'ok')
    def log_message(self, *args):
        pass


class TestHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(('127.0.0.1', 0), StatusHandler)
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f'http://127.0.0.1:{cls.http.server_port}'
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown(); cls.http.server_close(); cls.thread.join()
    def test_success(self):
        for code in (200,204):
            with self.subTest(code=code):
                self.assertTrue(app_health.check(f'{self.url}/{code}').up)
    def test_failures(self):
        for code in (302,404,500):
            with self.subTest(code=code):
                result = app_health.check(f'{self.url}/{code}')
                self.assertFalse(result.up)
                self.assertEqual(result.status, code)
    def test_timeout(self):
        self.assertFalse(app_health.check(f'{self.url}/slow', 0.05).up)
    def test_connection_error(self):
        # Bound but not listening: no race with another process taking the port.
        import socket
        with socket.socket() as s:
            s.bind(('127.0.0.1',0))
            self.assertFalse(app_health.check(f'http://127.0.0.1:{s.getsockname()[1]}', 1).up)


class TestWisecow(unittest.TestCase):
    def test_render_escapes_html(self):
        with patch('app.server.subprocess.run', side_effect=[subprocess.CompletedProcess([],0,'fortune'), subprocess.CompletedProcess([],0,'<cow>')]):
            self.assertIn(b'&lt;cow&gt;', server.render_cow())
    def test_tls_and_health(self):
        with tempfile.TemporaryDirectory() as d:
            cert, key = Path(d)/'cert.pem', Path(d)/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',str(key),'-out',str(cert)], check=True, capture_output=True)
            with server.Server(('127.0.0.1',0), server.Handler) as http:
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.minimum_version = ssl.TLSVersion.TLSv1_2
                ctx.load_cert_chain(cert,key)
                http.socket = ctx.wrap_socket(http.socket,server_side=True)
                thread = threading.Thread(target=http.serve_forever,daemon=True); thread.start()
                try:
                    url = f'https://localhost:{http.server_port}'
                    self.assertFalse(app_health.check(url+'/healthz').up)
                    with patch('app.server.render_cow', return_value=b'<pre>cow</pre>'):
                        for route in ('/','/healthz','/readyz'):
                            self.assertTrue(app_health.check(url+route, ca=str(cert)).up)
                        self.assertEqual(app_health.check(url+'/missing', ca=str(cert)).status,404)
                    with patch('app.server.render_cow', side_effect=OSError('dependency unavailable')):
                        self.assertEqual(app_health.check(url+'/readyz', ca=str(cert)).status,503)
                finally:
                    http.shutdown(); thread.join()


if __name__ == '__main__':
    unittest.main()
