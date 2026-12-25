"""Clique duas vezes para abrir o app."""
import runpy
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent / "app"
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

import atualizar  # noqa: E402

if atualizar.NOVA.exists():
    import servidor
    if not servidor.ja_aberto() or servidor.pedir_para_encerrar():
        atualizar.aplicar()
    for nome in ("servidor", "atualizar", "janela"):  # recarrega o que acabou de ser trocado
        sys.modules.pop(nome, None)
runpy.run_path(str(APP / "servidor.py"), run_name="__main__")
