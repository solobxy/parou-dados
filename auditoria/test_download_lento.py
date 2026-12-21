"""Um servidor que manda bytes aos poucos não prende o construtor; um ficheiro cortado a meio não passa por bom."""
import http.server, os, sys, threading, time
sys.path.insert(0, os.getcwd())
import construir_dados as cd
falhas = 0
def ok(nome, c, e=""):
    global falhas
    falhas += not c; print("OK     " if c else "FALHOU ", nome, "" if c else e)
class S(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200)
        if self.path == "/bom":
            self.send_header("Content-Length", "3000000"); self.end_headers(); self.wfile.write(b"x" * 3000000); return
        if self.path == "/cortado":
            self.send_header("Content-Length", "1000"); self.end_headers(); self.wfile.write(b"x" * 10); return
        self.end_headers()
        try:
            for _ in range(200):
                self.wfile.write(b"x"); self.wfile.flush(); time.sleep(0.1)
        except OSError: pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), S); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{srv.server_port}"
ok("ficheiro normal chega inteiro", len(cd.http_get(U + "/bom")[1]) == 3000000)
cd.PRAZO_MINIMO_S = 1
t = time.time()
try: cd.http_get(U + "/lento", timeout=0.5); erro = ""
except Exception as e: erro = str(e)
ok("servidor a pingar: desiste no prazo", "demasiado lento" in erro and time.time() - t < 3, f"{erro} {time.time() - t:.1f}s")
try: cd.http_get(U + "/cortado"); erro = ""
except Exception as e: erro = f"{type(e).__name__} {e}"
ok("ficheiro cortado a meio dá erro", erro != "", erro)
sys.exit(1 if falhas else 0)
