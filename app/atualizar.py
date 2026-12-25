"""Atualização automática: baixa a versão nova do GitHub com o app aberto e troca os arquivos na próxima abertura.

Nunca mexe na pasta progresso/. Na cópia de desenvolvimento (com .git) não faz nada.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REPO = "Charlie-Cesar/pokemon-companion"
PACOTE = "atualizacao.zip"
AREA = RAIZ / ".atualizacao"
NOVA, ANTIGA = AREA / "nova", AREA / "antiga"
PERMITIDOS = re.compile(r"(Abrir\.pyw|LEIA-ME\.txt|app/[\w-]+\.(py|json|ico)|app/web/.+|dados/.+)")
TAMANHO_MAXIMO = 1_000_000_000
estado = {"versao": None, "nova": None, "situacao": "em dia"}
acordar = threading.Event()  # o botão "Procurar de novo"
CURL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "curl.exe"


def versao_em(pasta):
    return json.loads((pasta / "app" / "versao.json").read_text(encoding="utf8"))["versao"]


def numeros(versao):
    return tuple(int(n) for n in versao.lstrip("v").split("."))


def apagar(caminho):
    shutil.rmtree(caminho, ignore_errors=True)


def pedir(url, tipo):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pokemon-companion", "Accept": tipo}), timeout=20)
    except urllib.error.HTTPError:
        raise
    except urllib.error.URLError as erro:
        # O Windows só instala alguns certificados raiz quando um programa dele pede, e o Python não pede.
        # O curl do Windows pede, e confere o certificado do mesmo jeito.
        if not CURL.exists():
            raise
        saida = tempfile.TemporaryFile()
        r = subprocess.run([str(CURL), "-fsSL", "--proto", "=https", "--connect-timeout", "20", "--max-time", "900", "-A", "pokemon-companion", "-H", f"Accept: {tipo}", url],
                           stdin=subprocess.DEVNULL, stdout=saida, stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
        if r.returncode:
            saida.close()
            raise OSError(f"{erro.reason}; curl {r.returncode}: {r.stderr.decode(errors='replace').strip()}") from erro
        saida.seek(0)
        return saida


def baixar(anexo):
    AREA.mkdir(exist_ok=True)
    arquivo, soma, total = AREA / PACOTE, hashlib.sha256(), 0
    with pedir(anexo["url"], "application/octet-stream") as r, open(arquivo, "wb") as f:
        while bloco := r.read(1 << 18):
            total += len(bloco)
            if total > TAMANHO_MAXIMO:
                raise ValueError("pacote grande demais")
            soma.update(bloco)
            f.write(bloco)
    if anexo["digest"] != f"sha256:{soma.hexdigest()}":
        raise ValueError("o pacote chegou danificado")
    return arquivo


def preparar(arquivo, versao):
    """Extrai em uma pasta provisória. Só vira NOVA depois de completa."""
    provisoria = AREA / "extraindo"
    apagar(provisoria)
    with zipfile.ZipFile(arquivo) as z:
        nomes = [n for n in z.namelist() if not n.endswith("/")]
        if not all(PERMITIDOS.fullmatch(n) and ".." not in n.split("/") for n in nomes) or sum(i.file_size for i in z.infolist()) > TAMANHO_MAXIMO:
            raise ValueError("o pacote tem arquivos inesperados")
        z.extractall(provisoria)
    if versao_em(provisoria) != versao:
        raise ValueError("o pacote é de outra versão")
    apagar(NOVA)
    provisoria.rename(NOVA)
    arquivo.unlink()


def acompanhar():
    """Roda em segundo plano enquanto o app está aberto: procura ao abrir e de tempos em tempos."""
    while True:
        procurar()
        if estado["situacao"] in ("pronta", "desenvolvimento"):
            return
        acordar.wait(300 if estado["situacao"] == "erro" else 1800)
        acordar.clear()


def procurar():
    """Sem internet ou com qualquer erro, o app continua na versão atual."""
    try:
        estado.pop("erro", None)
        estado["versao"] = versao_em(RAIZ)
        if (RAIZ / ".git").exists():
            estado["situacao"] = "desenvolvimento"
            return
        estado["situacao"] = "procurando"
        with pedir(f"https://api.github.com/repos/{REPO}/releases/latest", "application/vnd.github+json") as r:
            ultima = json.load(r)
        versao = ultima["tag_name"].lstrip("v")
        if numeros(versao) <= numeros(estado["versao"]):
            estado["situacao"] = "em dia"
            return
        estado.update(nova=versao, situacao="baixando")
        if not (NOVA.exists() and versao_em(NOVA) == versao):
            preparar(baixar(next(a for a in ultima["assets"] if a["name"] == PACOTE)), versao)
        estado["situacao"] = "pronta"
    except Exception as erro:  # nada daqui pode atrapalhar o app; a tela mostra que não deu
        estado.update(situacao="erro", erro=str(erro) or type(erro).__name__)


def pecas(pasta):
    """O que é trocado por inteiro: pastas grandes de uma vez, arquivos um a um. A versão fica por último."""
    soltos = [p for p in (*pasta.glob("*.*"), *(pasta / "app").glob("*.*")) if p.is_file()]
    todas = [pasta / "dados", pasta / "app" / "web", *soltos]
    return sorted((p.relative_to(pasta) for p in todas if p.exists()), key=lambda p: p.name == "versao.json")


def aplicar():
    """Chamado antes de o app abrir. Se algo falhar no meio, devolve tudo como estava."""
    if not NOVA.exists():
        apagar(ANTIGA)
        return False
    try:
        valida = numeros(versao_em(NOVA)) > numeros(versao_em(RAIZ))
    except (OSError, ValueError, KeyError):
        valida = False
    if (RAIZ / ".git").exists() or not valida:
        apagar(NOVA)
        return False
    apagar(ANTIGA)
    trocadas = []
    try:
        for rel in pecas(NOVA):
            destino, copia = RAIZ / rel, ANTIGA / rel
            copia.parent.mkdir(parents=True, exist_ok=True)
            havia = destino.exists()
            if havia:
                os.rename(destino, copia)
            trocadas.append((destino, copia, havia))
            os.rename(NOVA / rel, destino)
    except OSError:
        for destino, copia, havia in reversed(trocadas):
            if destino.is_dir():
                apagar(destino)
            else:
                destino.unlink(missing_ok=True)
            if havia:
                os.rename(copia, destino)
        apagar(NOVA)  # baixa de novo na próxima vez
        return False
    apagar(NOVA)
    apagar(ANTIGA)
    return True
