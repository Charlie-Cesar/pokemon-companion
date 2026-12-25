"""Anda pelos jogos de Game Boy e Game Boy Color para descobrir o que é preciso para alcançar cada lugar.

A leitura do terreno fica no módulo da geração (gen1.py, gen2.py). Personagens não contam como obstáculo.
"""
import importlib
from collections import Counter, defaultdict, deque

import alcance
from alcance import antes  # noqa: F401  (usado por cenas.py pelo mesmo nome)
from comum import J

G = importlib.import_module(J.MOTOR)
mapas, layouts, secoes, usados, script_warp, mapa = G.mapas, G.layouts, G.secoes, G.usados, G.script_warp, G.mapa
dive_warp, LADO = {}, {(0, -1): "up", (0, 1): "down", (-1, 0): "left", (1, 0): "right"}


_passos = {}


def _entrar(mid, x, y):
    g = mapa(mid)
    i = y * g.w + x
    return mid, i, g.agua[i]


def passos(e):
    """[(o que é preciso, casa seguinte)] a partir de uma casa. Fica guardado: só o que se tem muda de uma volta para outra."""
    if e in _passos:
        return _passos[e]
    mid, i, agua = e
    g, saida = mapa(mid), []
    x, y = i % g.w, i // g.w
    if i in g.warps:
        saida.append((frozenset(), _entrar(*g.warps[i])))
    for d, lado in LADO.items():
        if not g.sai(i, d):
            continue
        nx, ny, dest, dm = x + d[0], y + d[1], g, mid
        if g.pula(i, d):  # degrau: cai duas casas adiante
            nx, ny = nx + d[0], ny + d[1]
            if 0 <= nx < g.w and 0 <= ny < g.h and g.livre[ny * g.w + nx]:
                saida.append((frozenset(), (mid, ny * g.w + nx, False)))
                continue
            nx, ny = nx - d[0], ny - d[1]
        if not (0 <= nx < g.w and 0 <= ny < g.h):
            for k in g.m["connections"]:
                if k["direction"] != lado:
                    continue
                o = mapa(k["map"])
                tx, ty = (nx - k["offset"], o.h - 1 if d[1] < 0 else 0) if d[1] else (o.w - 1 if d[0] < 0 else 0, ny - k["offset"])
                if 0 <= tx < o.w and 0 <= ty < o.h:
                    nx, ny, dest, dm = tx, ty, o, k["map"]
                    break
            else:
                continue
        j = ny * dest.w + nx
        entra = dest.entra(i if dest is g else None, j, d, agua)  # verdadeiro, falso ou o golpe que faz passar
        if not entra or not (dest.agua[j] or dest.livre[j]):
            continue
        quer = {*dest.obst.get(j, ()), *([entra] if entra is not True else [])}
        saida.append((frozenset({*quer, "Surf"}), (dm, j, True)) if dest.agua[j] else (frozenset(quer), (dm, dest.leva.get(j, j), False)))
    _passos[e] = saida
    return saida


def andar(tem, inicio=J.INICIO, pais=None):
    """Conjunto de casas {mapa: {índice}} alcançáveis com as habilidades dadas. pais, se dado, recebe de onde se veio."""
    tem, foi_script = set(tem), set()
    primeira = _entrar(*inicio)
    visto, fila = {primeira}, deque([primeira])
    if pais is not None:
        pais[primeira] = None
    while fila:
        atual = fila.popleft()
        novos = passos(atual)
        if atual[0] not in foi_script:
            foi_script.add(atual[0])
            novos = [(set(hab), _entrar(d, dx, dy)) for d, dx, dy, *hab in script_warp.get(atual[0], ())] + novos
        for quer, e in novos:
            if e not in visto and quer <= tem:
                visto.add(e)
                fila.append(e)
                if pais is not None:
                    pais[e] = atual
    saida = defaultdict(set)
    for mid, i, _ in visto:
        saida[mid].add(i)
    return saida


class Alcance(alcance.Alcance):
    andar, mapa = staticmethod(andar), staticmethod(mapa)
    balcao = staticmethod(lambda g, i: i in g.balcao)


if __name__ == "__main__":
    a = Alcance()
    print("mapas alcançados", len(a.tudo), "de", len(usados), "| faltam:", [m[4:] for m in usados if m not in a.tudo])
    c, ruins = Counter(), []
    for mid in usados:
        for tipo, x, y, nome in G.pontos(mid):
            obrig, alt, exato = a.precisa(mid, x, y)
            txt = " + ".join(obrig) + (" | " + " ou ".join("+".join(x) for x in alt) if alt else "")
            c[txt] += 1
            if not exato:
                ruins.append(f"{mid}:{nome}({x},{y}) {obrig}")
    for k, v in c.most_common():
        print(v, k or "nada")
    print("sem caminho exato:", len(ruins), *ruins, sep="\n  ")
