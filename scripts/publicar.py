"""Publica uma versão no GitHub. Quem já usa o app recebe na próxima vez que abrir.

Uso: python scripts/publicar.py 1.1.0 "O que mudou, em uma ou duas frases."
Só monta os pacotes, sem publicar nada: acrescente --so-montar
"""
import json
import subprocess
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import atualizar  # noqa: E402

PYTHON = RAIZ / "fonte" / "python" / "python-embed.zip"  # python.org, "Windows embeddable package (64-bit)"
SAIDA = RAIZ / "fonte" / "pacotes"
PASTA = "Pokemon Companion"
BAT = '@echo off\r\nstart "" "%~dp0python\\pythonw.exe" "%~dp0Abrir.pyw"\r\n'
LEIA = """POKÉMON COMPANION

Para abrir: dois cliques em "Abrir Pokemon Companion.bat".
Se o Windows avisar que protegeu o computador, clique em "Mais informações" e em "Executar assim mesmo".

Para deixar na barra de tarefas: com o app aberto, clique com o botão direito no ícone dele na barra e escolha "Fixar na barra de tarefas".

O app abre em janela própria com o Edge, o Chrome ou o Brave. Se o computador não tiver nenhum deles, abre em uma aba do navegador padrão, como o Firefox. Nesse caso, para ter um atalho, clique com o botão direito no .bat e escolha "Enviar para" e "Área de trabalho (criar atalho)".

O app procura versões novas sozinho quando você abre. A nova entra na próxima abertura.
Seu progresso fica na pasta "progresso" e não é alterado nas atualizações.
Projeto de fã, gratuito, sem ligação com Nintendo, Game Freak ou The Pokémon Company.
"""


def rodar(*args):
    return subprocess.run(args, cwd=RAIZ, check=True, capture_output=True, text=True, encoding="utf8").stdout.strip()


def arquivos():
    """Só o que está no git, para nunca levar progresso nem perfil do navegador."""
    nomes = rodar("git", "-c", "core.quotepath=off", "ls-files", "Abrir.pyw", "app", "dados").splitlines()
    fora = [n for n in nomes if not atualizar.PERMITIDOS.fullmatch(n)]
    assert nomes and not fora, f"arquivos que a atualização recusaria: {fora[:5]}"
    return nomes


def montar():
    SAIDA.mkdir(parents=True, exist_ok=True)
    nomes = arquivos()
    leve, completo = SAIDA / atualizar.PACOTE, SAIDA / "PokemonCompanion.zip"
    with zipfile.ZipFile(leve, "w", zipfile.ZIP_DEFLATED) as a, zipfile.ZipFile(completo, "w", zipfile.ZIP_DEFLATED) as c:
        for n in nomes:
            a.write(RAIZ / n, n)
            c.write(RAIZ / n, f"{PASTA}/{n}")
        a.writestr("LEIA-ME.txt", LEIA)
        c.writestr(f"{PASTA}/LEIA-ME.txt", LEIA)
        c.writestr(f"{PASTA}/Abrir Pokemon Companion.bat", BAT)
        with zipfile.ZipFile(PYTHON) as p:
            for n in p.namelist():
                c.writestr(f"{PASTA}/python/{n}", p.read(n))
    return leve, completo


def main():
    versao, texto = sys.argv[1], sys.argv[2]
    atualizar.numeros(versao)
    (RAIZ / "app" / "versao.json").write_text(json.dumps({"versao": versao}) + "\n", encoding="utf8")
    if "--so-montar" not in sys.argv:
        rodar("git", "add", "app/versao.json")
        if rodar("git", "status", "--porcelain", "--untracked-files=no") not in ("", "M  app/versao.json"):
            sys.exit("Há mudanças fora do git. Faça o commit antes de publicar.")
        if rodar("git", "diff", "--cached", "--name-only"):
            rodar("git", "commit", "-q", "-m", f"Versão {versao}\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>")
    pacotes = montar()
    for p in pacotes:
        print(p.name, f"{p.stat().st_size / 1e6:.1f} MB")
    if "--so-montar" in sys.argv:
        return
    rodar("git", "push", "-q", "origin", "HEAD")
    print(rodar("gh", "release", "create", f"v{versao}", *map(str, pacotes), "--repo", atualizar.REPO, "--target", rodar("git", "rev-parse", "HEAD"),
                "--title", f"Versão {versao}", "--notes", texto + "\n\nPara instalar, baixe **PokemonCompanion.zip**, extraia e abra o `.bat`. Quem já tem o app recebe esta versão sozinho."))


main()
