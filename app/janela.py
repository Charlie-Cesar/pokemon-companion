"""Dá à janela do Edge a identidade do app na barra de tarefas.

Sem isto o Windows acha que a janela é do Edge, e fixá-la guardaria um atalho que não liga o servidor.
Com isto, "Fixar na barra de tarefas" guarda o comando que abre o app, com o nome e o ícone dele.
"""
import ctypes
import sys
import time
import uuid
from ctypes import wintypes
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
IDENTIDADE = "PokemonCompanion.App"
VT_LPWSTR = 31
SET_VALUE, COMMIT, RELEASE = 6, 7, 2  # posições na tabela de IPropertyStore

user32 = ctypes.WinDLL("user32")
VISITA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


class Guid(ctypes.Structure):
    _fields_ = [("bytes", ctypes.c_ubyte * 16)]

    def __init__(self, texto):
        super().__init__((ctypes.c_ubyte * 16)(*uuid.UUID(texto).bytes_le))


class Chave(ctypes.Structure):
    _fields_ = [("grupo", Guid), ("numero", wintypes.DWORD)]


class Valor(ctypes.Structure):
    _fields_ = [("tipo", ctypes.c_ushort), ("reservado", ctypes.c_ushort * 3), ("texto", ctypes.c_wchar_p), ("resto", ctypes.c_void_p)]


IPROPERTYSTORE = Guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99")
APPUSERMODEL = "9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3"


def comando():
    """O mesmo que dois cliques em Abrir.pyw, sem abrir terminal."""
    python = Path(sys.executable).with_name("pythonw.exe")
    return f'"{python if python.exists() else sys.executable}" "{RAIZ / "Abrir.pyw"}"'


def identificar(janela):
    loja = ctypes.c_void_p()
    if ctypes.windll.shell32.SHGetPropertyStoreForWindow(wintypes.HWND(janela), ctypes.byref(IPROPERTYSTORE), ctypes.byref(loja)) != 0:
        return False
    tabela = ctypes.cast(loja, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents

    def chamar(posicao, *args, tipos=()):
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *tipos)(tabela[posicao])(loja, *args)

    # a identidade vem por último: é ela que faz o Windows ler o resto
    dados = {2: comando(), 3: f"{RAIZ / 'app' / 'icone.ico'},0", 4: "Pokémon Companion", 5: IDENTIDADE}
    try:
        certo = [chamar(SET_VALUE, ctypes.byref(Chave(Guid(APPUSERMODEL), n)), ctypes.byref(Valor(VT_LPWSTR, texto=t)),
                        tipos=(ctypes.c_void_p, ctypes.c_void_p)) == 0 for n, t in dados.items()]
        chamar(COMMIT)
        return all(certo)
    finally:
        chamar(RELEASE)


def janelas_de(pid):
    achadas = []

    @VISITA
    def ver(janela, _):
        dono = wintypes.DWORD()
        user32.GetWindowThreadProcessId(wintypes.HWND(janela), ctypes.byref(dono))
        if dono.value == pid and user32.IsWindowVisible(wintypes.HWND(janela)):
            achadas.append(janela)
        return True

    user32.EnumWindows(ver, 0)
    return achadas


def acompanhar(processo):
    """Identifica cada janela que o Edge abrir. Repete no começo porque ele grava a própria identidade ao carregar a página."""
    ctypes.windll.ole32.CoInitialize(None)
    vezes = {}
    while processo.poll() is None:
        for j in janelas_de(processo.pid):
            if vezes.get(j, 0) < 8:
                vezes[j] = vezes.get(j, 0) + 1
                identificar(j)
        time.sleep(0.5 if any(v < 8 for v in vezes.values()) or not vezes else 2)
