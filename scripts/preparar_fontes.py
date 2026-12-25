"""Baixa as fontes (pret/pokeemerald, pret/pokefirered e pret/pokeruby) nas versões usadas por este projeto."""
import subprocess
from comum import FONTE, EMERALD, RUBY

VERSOES = [
    (EMERALD, "https://github.com/pret/pokeemerald.git", "d2e25d26edb99e4341377c8c42af1c41e452a635"),
    (FONTE / "pokefirered", "https://github.com/pret/pokefirered.git", "ce6406d8c2eaf46d543c8a2606de0c3cb1951982"),
    (RUBY, "https://github.com/pret/pokeruby.git", "5784633ce4ef7ade1a7f2d2d0c288e3d5e6cdd7f"),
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
