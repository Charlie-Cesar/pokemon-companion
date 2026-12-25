"""Leitura dos arquivos da decompilação, usada por todos os scripts."""
import importlib
import json
import os
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTE = RAIZ / "fonte"
EMERALD = FONTE / "pokeemerald"
RUBY = FONTE / "pokeruby"
DADOS = RAIZ / "dados"

# o jogo vem do nome dado na linha de comando; os processos auxiliares recebem pelo ambiente
JOGOS = {"emerald": "jogo_emerald", "firered": "jogo_frlg", "leafgreen": "jogo_frlg", "ruby": "jogo_rs", "sapphire": "jogo_rs",
         "red": "jogo_rby", "blue": "jogo_rby", "yellow": "jogo_rby"}
JOGO = next((a for a in sys.argv[1:] if a in JOGOS), os.environ.get("COMPANION_JOGO", "emerald"))
os.environ["COMPANION_JOGO"] = JOGO
J = importlib.import_module(JOGOS[JOGO])
BASE = FONTE / J.PASTA

SIGLAS = {"TM", "HM", "HP", "PP", "SP", "SS", "PC", "TV", "EXP", "NPC", "B1F", "B2F", "1F", "2F", "3F", "4F", "5F"}


def versao(texto, define):
    """Resolve os trechos que mudam entre FireRed e LeafGreen (#if em C, .ifdef nos scripts)."""
    if define is None or not re.search(r"FIRERED|LEAFGREEN", texto):
        return texto
    saida, pilha = [], []  # pilha: (esta parte vale, alguma parte já valeu)
    for l in texto.splitlines():
        m = re.match(r"\s*[#.](ifdef|ifndef|if|elif|elseif|else|endif)\b(.*)", l)
        if not m:
            if all(p[0] for p in pilha):
                saida.append(l)
            continue
        cmd, cond = m.groups()
        if cmd == "endif":
            pilha.pop()
            continue
        vale = define in cond if re.search(r"FIRERED|LEAFGREEN", cond) else cmd == "ifndef"
        if cmd in ("if", "ifdef", "ifndef"):
            pilha.append((vale, vale))
        else:
            _, ja = pilha.pop()
            vale = not ja and (cmd == "else" or vale)
            pilha.append((vale, ja or vale))
    assert not pilha
    return "\n".join(saida) + "\n"


def ler(rel, base=None, define=None):
    return versao(((base or BASE) / rel).read_text(encoding="utf8"), define or (J.DEFINE if base is None else None))


def ler_json(rel, base=None):
    return json.loads(((base or BASE) / rel).read_text(encoding="utf8"))


def gravar(caminho, obj):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf8")


def titulo(s):
    """O jogo escreve tudo em maiúsculas; aqui vira 'Route 102', 'Double-Edge', 'Mr. Mime'."""
    def palavra(m):
        p = m.group(0)
        return p if p in SIGLAS or re.fullmatch(r"[A-Z]{0,2}\d+[A-Z]?", p) else p[0].upper() + p[1:].lower()
    t = re.sub(r"[A-Za-zé0-9]+(?:'[A-Za-z]+)?", palavra, s)
    return re.sub(r"(?<= )(Of|The|And)(?= )", lambda m: m.group(0).lower(), t) if len(s) < 40 else t


def textos(rel):
    """[CHAVE] = _("TEXTO") -> {chave: texto}"""
    return dict(re.findall(r'\[(\w+)\]\s*=\s*_\("([^"]*)"\)', ler(rel)))


def strings_c(rel):
    """static const u8 sNome[] = _("a\\n" "b"); -> {sNome: 'a b'}"""
    saida = {}
    for nome, corpo in re.findall(r"([sg]\w+)\[\]\s*=\s*_\(((?:\s*\"[^\"]*\")+)\)", ler(rel)):
        saida[nome] = "".join(re.findall(r'"([^"]*)"', corpo)).replace("-\\n", "-").replace("\\n", " ").strip()
    return saida


def blocos(rel, prefixo):
    """[PREFIXO_X] = { ... }, -> {PREFIXO_X: corpo}"""
    return dict(re.findall(r"\n    \[(" + prefixo + r"\w+)\]\s*=\s*\n?\s*\{((?:(?!\n    \[).)*?)\n    \}", ler(rel), re.S))


def campo(corpo, nome):
    m = re.search(r"\." + nome + r"\s*=\s*(.+?),\s*(?:\n|$)", corpo)
    return m.group(1).strip() if m else None


def somar(e, versao, vs, onde=None):
    """Junta uma tabela de encontros às listas de versões e, se dado, de lugares por espécie."""
    for k in e:
        if k.endswith("mons"):
            for mon in e[k]["mons"]:
                vs[mon["species"]].add(versao)
                if onde is not None:
                    r = onde[mon["species"]].setdefault((versao, e["map"]), [100, 0])
                    r[:] = min(r[0], mon["min_level"]), max(r[1], mon["max_level"])
