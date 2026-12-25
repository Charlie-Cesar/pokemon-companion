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


def andar(tem, inicio=J.INICIO, pais=None):
    """Conjunto de casas {mapa: {índice}} alcançáveis com as habilidades dadas. pais, se dado, recebe de onde se veio."""
    tem, visto, fila, foi_script = set(tem), set(), deque(), set()
    atual = None

    def por(mid, i, agua):
        e = (mid, i, agua)
        if e not in visto:
            visto.add(e)
            fila.append(e)
            if pais is not None:
                pais[e] = atual

    def entrar(mid, x, y):
        g = mapa(mid)
        i = y * g.w + x
        por(mid, i, g.agua[i])

    entrar(*inicio)
    while fila:
        mid, i, agua = atual = fila.popleft()
        g = mapa(mid)
        x, y = i % g.w, i // g.w
        if mid not in foi_script:
            foi_script.add(mid)
            for d, dx, dy, *hab in script_warp.get(mid, ()):
                if set(hab) <= tem:
                    entrar(d, dx, dy)
        if i in g.warps:
            entrar(*g.warps[i])
        for d, lado in LADO.items():
            if not g.sai(i, d):
                continue
            nx, ny, dest, dm = x + d[0], y + d[1], g, mid
            if g.pula(i, d):  # degrau: cai duas casas adiante
                nx, ny = nx + d[0], ny + d[1]
                if 0 <= nx < g.w and 0 <= ny < g.h and g.livre[ny * g.w + nx]:
                    por(mid, ny * g.w + nx, False)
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
            if not set(dest.obst.get(j, ())) <= tem or not dest.entra(i if dest is g else None, j, d, agua, tem):
                continue
            if dest.agua[j]:
                if "Surf" in tem:
                    por(dm, j, True)
            elif dest.livre[j]:
                por(dm, dest.leva.get(j, j), False)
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
