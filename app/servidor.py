"""Servidor local: entrega a interface e grava o progresso em disco. Só atende este PC."""
import ctypes
import json
import mimetypes
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import atualizar  # noqa: E402
import janela  # noqa: E402

WEB, DADOS = RAIZ / "app" / "web", RAIZ / "dados"
PROGRESSO = Path(os.environ.get("COMPANION_PROGRESSO", RAIZ / "progresso"))
ARQUIVO, BACKUPS = PROGRESSO / "progresso.json", PROGRESSO / "backups"
PORTA = int(os.environ.get("COMPANION_PORTA", 48213))
ENDERECO = f"http://127.0.0.1:{PORTA}"
VAZIO = {"app": "pokemon-companion", "versao": 1, "status": {}, "jogos": {}}
MAX_BACKUPS = 20
# Navegadores que abrem um site em janela própria. Sem nenhum deles, vale o navegador padrão (Firefox, por exemplo).
JANELA_PROPRIA = ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe", "BraveSoftware/Brave-Browser/Application/brave.exe")
ESPERA_SEM_ABAS = 600  # segundos com todas as abas fechadas até o app desligar
paginas = set()  # abas abertas agora
encerrar = threading.Event()
trava = threading.Lock()
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("image/webp", ".webp")


def ler_progresso():
    if not ARQUIVO.exists():
        return json.loads(json.dumps(VAZIO))
    return json.loads(ARQUIVO.read_text(encoding="utf8"))


def gravar_progresso(dados):
    """Grava em arquivo temporário e troca, para nunca deixar o progresso pela metade."""
    PROGRESSO.mkdir(parents=True, exist_ok=True)
    tmp = ARQUIVO.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, ARQUIVO)


def fazer_backup(motivo):
    if not ARQUIVO.exists():
        return
    BACKUPS.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")
    (BACKUPS / f"{carimbo}_{motivo}.json").write_bytes(ARQUIVO.read_bytes())
    for velho in sorted(BACKUPS.glob("*.json"))[:-MAX_BACKUPS]:
        velho.unlink()


def aplicar(dados, caminho, valor):
    """Muda um único campo. valor None apaga e remove os níveis que ficarem vazios."""
    if not (isinstance(caminho, list) and 2 <= len(caminho) <= 6 and caminho[0] in ("status", "jogos")
            and all(isinstance(c, str) and 0 < len(c) <= 80 for c in caminho)):
        raise ValueError("caminho inválido")
    if not (valor is None or isinstance(valor, (bool, str))) or (isinstance(valor, str) and len(valor) > 20000):
        raise ValueError("valor inválido")
    niveis, no = [], dados
    for c in caminho[:-1]:
        niveis.append((no, c))
        no = no.setdefault(c, {})
        if not isinstance(no, dict):
            raise ValueError("caminho inválido")
    if valor is None:
        no.pop(caminho[-1], None)
        for pai, c in reversed(niveis[1:]):
            if not pai[c]:
                del pai[c]
    else:
        no[caminho[-1]] = valor


def validar_importado(d):
    if not (isinstance(d, dict) and d.get("app") == VAZIO["app"] and d.get("versao") == 1
            and isinstance(d.get("status"), dict) and isinstance(d.get("jogos"), dict)):
        raise ValueError("Este arquivo não é um backup deste app.")
    if not all(isinstance(v, str) for v in d["status"].values()):
        raise ValueError("O backup está danificado.")
    for jogo in d["jogos"].values():
        if not (isinstance(jogo, dict) and all(isinstance(jogo.get(k, {}), dict) for k in ("pokemon", "coletados"))
                and all(isinstance(p, dict) for p in jogo.get("pokemon", {}).values())):
            raise ValueError("O backup está danificado.")
    return {k: d[k] for k in VAZIO}


class Pedido(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def responder(self, codigo, corpo, tipo="application/json; charset=utf-8", extra=None):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode("utf8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def permitido(self):
        """Barra outros sites abertos no navegador."""
        origem = self.headers.get("Origin")
        return self.headers.get("Host") == f"127.0.0.1:{PORTA}" and origem in (None, ENDERECO)

    def do_GET(self):
        if not self.permitido():
            return self.responder(403, {"erro": "acesso negado"})
        rota = unquote(urlsplit(self.path).path)
        if rota == "/api/ping":
            return self.responder(200, {"app": VAZIO["app"]})
        if rota == "/api/atualizacao":
            return self.responder(200, atualizar.estado)
        if rota == "/api/aberta":
            return self.acompanhar_aba()
        if rota in ("/api/progresso", "/api/exportar"):
            try:
                with trava:
                    dados = ler_progresso()
            except (ValueError, OSError):
                return self.responder(500, {"erro": "Não consegui ler progresso.json. Nada foi alterado; há cópias em progresso/backups."})
            extra = {}
            if rota == "/api/exportar":
                extra["Content-Disposition"] = f'attachment; filename="pokemon-progresso-{datetime.now():%Y-%m-%d}.json"'
            return self.responder(200, dados, extra=extra)
        base, rel = (DADOS, rota[7:]) if rota.startswith("/dados/") else (WEB, rota.lstrip("/") or "index.html")
        alvo = (base / rel).resolve()
        if not alvo.is_relative_to(base) or not alvo.is_file():
            return self.responder(404, {"erro": "não encontrado"})
        tipo = mimetypes.guess_type(alvo.name)[0] or "application/octet-stream"
        self.responder(200, alvo.read_bytes(), tipo + ("; charset=utf-8" if tipo.startswith("text/") else ""))

    def acompanhar_aba(self):
        """Conexão que fica aberta junto com a aba: quando ela cai, a aba foi fechada."""
        self.close_connection = True
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        paginas.add(self)
        try:
            while not encerrar.is_set():
                self.wfile.write(b":\n\n")
                time.sleep(1)
        except OSError:
            pass
        finally:
            paginas.discard(self)

    def do_POST(self):
        tam = int(self.headers.get("Content-Length") or 0)
        if tam > 5_000_000:
            self.close_connection = True
            return self.responder(413, {"erro": "arquivo grande demais"})
        corpo = self.rfile.read(tam)
        if not self.permitido() or self.headers.get("Content-Type") != "application/json":
            return self.responder(403, {"erro": "acesso negado"})
        if self.path == "/api/encerrar":  # pedido por Abrir.pyw para poder trocar os arquivos
            if not paginas:
                encerrar.set()
            return self.responder(200, {"ok": not paginas})
        if self.path == "/api/procurar":
            if atualizar.estado["situacao"] == "erro":
                atualizar.estado["situacao"] = "procurando"
                atualizar.acordar.set()
            return self.responder(200, atualizar.estado)
        try:
            pedido = json.loads(corpo)
            with trava:
                if self.path == "/api/progresso":
                    dados = ler_progresso()
                    aplicar(dados, pedido.get("caminho"), pedido.get("valor"))
                elif self.path == "/api/importar":
                    dados = validar_importado(pedido)
                    fazer_backup("antes-de-importar")
                else:
                    return self.responder(404, {"erro": "não encontrado"})
                gravar_progresso(dados)
            self.responder(200, dados if self.path == "/api/importar" else {"ok": True})
        except (ValueError, AttributeError) as e:
            self.responder(400, {"erro": str(e) if self.path == "/api/importar" and not isinstance(e, json.JSONDecodeError) else "Dados inválidos."})
        except OSError as e:
            self.responder(500, {"erro": f"Não consegui gravar no disco: {e}"})


def ja_aberto():
    try:
        with urllib.request.urlopen(ENDERECO + "/api/ping", timeout=1) as r:
            return json.load(r).get("app") == VAZIO["app"]
    except (OSError, ValueError):
        return False


def pedir_para_encerrar():
    """Desliga um app que ficou ligado sem nenhuma aba. Devolve False se ainda houver aba aberta."""
    pedido = urllib.request.Request(ENDERECO + "/api/encerrar", data=b"{}", headers={"Content-Type": "application/json"})
    for _ in range(5):  # uma aba recém-fechada leva um instante para ser notada
        try:
            with urllib.request.urlopen(pedido, timeout=2) as r:
                json.load(r)
        except (OSError, ValueError):
            pass
        time.sleep(1)
        if not ja_aberto():
            return True
    return False


def esperar_abas():
    """No navegador comum não há janela para acompanhar: desliga quando as abas ficam fechadas por um tempo."""
    ultima = time.monotonic()
    while not encerrar.wait(1):
        if paginas:
            ultima = time.monotonic()
        elif time.monotonic() - ultima > ESPERA_SEM_ABAS:
            return


def navegador():
    for exe in JANELA_PROPRIA:
        for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            if os.environ.get(base) and (caminho := Path(os.environ[base]) / exe).exists():
                return caminho
    return None


def abrir_janela():
    """Abre em janela própria e espera ela fechar. Devolve False se abriu em uma aba do navegador padrão."""
    exe = navegador()
    if not exe:
        webbrowser.open(ENDERECO)
        return False
    perfil = RAIZ / "app" / (".janela" if exe.name == "msedge.exe" else f".janela-{exe.stem}")
    processo = subprocess.Popen([str(exe), f"--app={ENDERECO}/", f"--user-data-dir={perfil}", "--no-first-run",
                                 "--no-default-browser-check", "--disable-background-mode", "--disable-sync", "--window-size=1500,950"])
    threading.Thread(target=janela.acompanhar, args=(processo,), daemon=True).start()
    threading.Thread(target=janela.consertar_atalhos, daemon=True).start()
    processo.wait()
    return True


def main():
    if ja_aberto():
        return abrir_janela()
    servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), Pedido)
    servidor.daemon_threads = True
    fazer_backup("ao-abrir")
    threading.Thread(target=atualizar.acompanhar, daemon=True).start()
    if "--sem-janela" in sys.argv:
        return servidor.serve_forever()
    linha = threading.Thread(target=servidor.serve_forever, daemon=True)
    linha.start()
    if not abrir_janela():
        esperar_abas()
    servidor.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:  # sem terminal, o erro precisa aparecer em uma janela
        if "--sem-janela" in sys.argv:
            raise
        ctypes.windll.user32.MessageBoxW(0, f"Não consegui abrir o app.\n\n{erro}", "Pokémon Companion", 0x10)
