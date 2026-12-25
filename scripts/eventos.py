"""Segue os scripts do jogo a partir de cada personagem ou objeto e acha o que cada um entrega."""
import re
from collections import deque

from comum import BASE, J, ler

# {troca: Pokémon que se recebe}; em FireRed e LeafGreen o nome da troca não diz qual é
TROCAS = dict(re.findall(r"\[(INGAME_TRADE_\w+)\]\s*=\s*\{.*?\.species = (SPECIES_\w+)", ler(J.TROCAS), re.S))
ESPECIES = set(re.findall(r"SPECIES_\w+", ler("include/constants/species.h")))
FIM = ("end", "return", "goto ", "releaseall_end", "step_end")
_rotulos = {}


def carregar():
    if _rotulos:
        return _rotulos
    arqs = list((BASE / "data/maps").glob("*/scripts.inc")) + list((BASE / "data/scripts").glob("*.inc")) + [BASE / "data/event_scripts.s"]
    for arq in arqs:
        atual = None
        texto = ler(arq.relative_to(BASE))
        for apelido, var in re.findall(r"^\s*\.(?:equ|set) (\w+),\s*(VAR_\w+)", texto, re.M):
            texto = re.sub(rf"\b{apelido}\b", var, texto)
        for i, l in enumerate(texto.splitlines(), 1):
            m = re.match(r"(\w+)::?\s*(?:@.*)?$", l)
            if m:
                if atual and not (_rotulos[atual]["linhas"] and _rotulos[atual]["linhas"][-1][1].startswith(FIM)):
                    _rotulos[atual]["segue"] = m.group(1)
                atual = m.group(1)
                _rotulos[atual] = {"linhas": [], "segue": None, "arq": arq}
            elif atual and l.strip() and not l.strip().startswith("@"):
                _rotulos[atual]["linhas"].append((i, l.strip()))
    return _rotulos


def alcancaveis(inicio):
    """Rótulos que podem rodar a partir de um script, em ordem."""
    rot, visto, fila = carregar(), [], deque([inicio])
    while fila:
        r = fila.popleft()
        if r in visto or r not in rot or re.search(r"_(Text|Movement)_", r):
            continue
        visto.append(r)
        for _, l in rot[r]["linhas"]:
            if l.startswith((".string", ".byte", ".2byte", ".4byte", "msgbox", "applymovement", "map_script")):
                continue
            fila.extend(x for x in re.findall(r"\w+", l) if x in rot)
        if rot[r]["segue"]:
            fila.append(rot[r]["segue"])
    return visto


def entregas(inicio):
    """[(rótulo, linha, comando, alvo, quantidade ou nível)]"""
    saida, rotulos = [], alcancaveis(inicio)
    for r in rotulos:
        for i, l in _rotulos[r]["linhas"]:
            l = re.sub(r"^giveitem_msg \w+, ", "giveitem ", l)
            v = re.match(r"(giveitem|additem|givemon) (VAR_\w+)(?:,\s*(\w+))?", l)
            if v:  # o item foi escolhido antes, num menu
                escolhas = [(r2, j, v.group(1), x.group(1), v.group(3)) for r2 in rotulos for j, l2 in _rotulos[r2]["linhas"]
                            if (x := re.match(rf"setvar {v.group(2)}, ((?:ITEM|SPECIES)_\w+)", l2)) and x.group(1) != "ITEM_NONE"]
                dado = "SPECIES_" + r.split("_EventScript_Give")[-1].upper()
                if dado in ESPECIES:  # o nome do script já diz qual é
                    escolhas = [e for e in escolhas if e[3] == dado]
                    saida += escolhas
                    continue
                saida += escolhas or [(r, i, "giveitem", "SORTEIO", None)]
                continue
            m = re.match(r"(giveitem|additem|setwildbattle|seteventmon|givemon|giveegg)\s+(\w+)(?:,\s*(\w+))?", l)
            if m:
                saida.append((r, i, m.group(1), m.group(2), m.group(3)))
            t = re.search(r"INGAME_TRADE_\w+", l)
            if t:
                saida.append((r, i, "trade", TROCAS[t.group(0)], None))
    return saida
