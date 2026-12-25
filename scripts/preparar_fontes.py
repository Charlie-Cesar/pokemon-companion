"""Baixa as fontes (repositórios do pret) nas versões usadas por este projeto."""
import subprocess
import sys
from pathlib import Path

from comum import FONTE, EMERALD, RUBY

VERSOES = [
    (EMERALD, "https://github.com/pret/pokeemerald.git", "d2e25d26edb99e4341377c8c42af1c41e452a635"),
    (FONTE / "pokefirered", "https://github.com/pret/pokefirered.git", "ce6406d8c2eaf46d543c8a2606de0c3cb1951982"),
    (RUBY, "https://github.com/pret/pokeruby.git", "5784633ce4ef7ade1a7f2d2d0c288e3d5e6cdd7f"),
    (FONTE / "pokered", "https://github.com/pret/pokered.git", "fb444ff0ae97dd6f020243b053e8ac42eb5878a5"),
    (FONTE / "pokeyellow", "https://github.com/pret/pokeyellow.git", "30b5c7d30456ec4af493b3a4b5d1bb870472b1fa"),
    (FONTE / "pokegold", "https://github.com/pret/pokegold.git", "d82abcc4064b6b6718eb6f6cd9b837217815adc3"),
    (FONTE / "pokecrystal", "https://github.com/pret/pokecrystal.git", "cd787f948bdf0d9b3ecf63912e98511fe5c96d66"),
]


def git(pasta, *args):
    return subprocess.run(["git", "-C", str(pasta), *args], check=True, capture_output=True, text=True).stdout.strip()


FONTE.mkdir(exist_ok=True)
for pasta, url, commit in VERSOES:
    if not (pasta / ".git").exists():
        pasta.mkdir(parents=True, exist_ok=True)
        git(pasta, "init", "-q")
        git(pasta, "remote", "add", "origin", url)
        git(pasta, "fetch", "-q", "--depth", "1", "origin", commit)
        git(pasta, "checkout", "-q", commit)
    atual = git(pasta, "rev-parse", "HEAD")
    print(pasta.name, "ok" if atual == commit else f"ATENÇÃO: versão diferente ({atual})")
# Ruby e Sapphire dividem o mesmo código: cada um vira uma pasta no formato do Emerald
subprocess.run([sys.executable, "-X", "utf8", str(Path(__file__).with_name("converter_rs.py"))], check=True)
