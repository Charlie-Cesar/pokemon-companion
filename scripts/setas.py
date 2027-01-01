"""Viagens que não usam porta: teleférico, barcos, elevadores, buracos no chão e mergulho.

Cada linha de VIAGENS é (mapa, x, y, destino, x, y): onde está o personagem, painel ou porta que faz a viagem, e onde ela
deixa o jogador. Os pontos de chegada vêm dos comandos warp dos scripts e de src/field_specials.c e src/seagallop.c.
"""
import re

from comum import JOGO

_HOENN = [
    ("ROUTE112_CABLE_CAR_STATION", 6, 6, "MT_CHIMNEY_CABLE_CAR_STATION", 6, 7), ("MT_CHIMNEY_CABLE_CAR_STATION", 6, 6, "ROUTE112_CABLE_CAR_STATION", 6, 7),
    # Mr. Briney: o barco para ao lado dele nos dois portos
    ("ROUTE104_MR_BRINEYS_HOUSE", 5, 3, "DEWFORD_TOWN", 12, 9), ("DEWFORD_TOWN", 12, 9, "ROUTE104_MR_BRINEYS_HOUSE", 5, 4),
    ("DEWFORD_TOWN", 12, 9, "ROUTE109", 21, 24), ("ROUTE109", 21, 24, "DEWFORD_TOWN", 12, 9),
    ("SLATEPORT_CITY_HARBOR", 8, 10, "SS_TIDAL_CORRIDOR", 1, 10), ("LILYCOVE_CITY_HARBOR", 8, 10, "SS_TIDAL_CORRIDOR", 1, 10),
    ("SS_TIDAL_CORRIDOR", 1, 11, "LILYCOVE_CITY_HARBOR", 8, 11), ("SS_TIDAL_CORRIDOR", 1, 11, "SLATEPORT_CITY_HARBOR", 8, 11),
    ("LILYCOVE_CITY_HARBOR", 8, 10, "SOUTHERN_ISLAND_EXTERIOR", 13, 22), ("SOUTHERN_ISLAND_EXTERIOR", 13, 23, "LILYCOVE_CITY_HARBOR", 8, 11),
    *[("ROUTE110_TRICK_HOUSE_ENTRANCE", 5, 2, f"ROUTE110_TRICK_HOUSE_PUZZLE{n}", 0, 21) for n in range(2, 9)],
    *[(f"LILYCOVE_CITY_DEPARTMENT_STORE_{a}F", 2, 1, f"LILYCOVE_CITY_DEPARTMENT_STORE_{b}F", 2, 1) for a in range(1, 6) for b in range(1, 6) if a != b],
]


def _torre(mapa, x, y, cx, cy):
    """Barco da Battle Frontier (Emerald) ou da Battle Tower (Ruby e Sapphire)."""
    return [v for porto in ("SLATEPORT_CITY_HARBOR", "LILYCOVE_CITY_HARBOR") for v in ((porto, 8, 10, mapa, cx, cy), (mapa, x, y, porto, 8, 11))]


_EMERALD = [
    *_torre("BATTLE_FRONTIER_OUTSIDE_WEST", 19, 68, 19, 67),
    ("LILYCOVE_CITY_HARBOR", 8, 10, "NAVEL_ROCK_HARBOR", 8, 4), ("NAVEL_ROCK_HARBOR", 8, 5, "LILYCOVE_CITY_HARBOR", 8, 11),
    ("LILYCOVE_CITY_HARBOR", 8, 10, "BIRTH_ISLAND_HARBOR", 8, 4), ("BIRTH_ISLAND_HARBOR", 8, 5, "LILYCOVE_CITY_HARBOR", 8, 11),
    ("LILYCOVE_CITY_HARBOR", 8, 10, "FARAWAY_ISLAND_ENTRANCE", 13, 38), ("FARAWAY_ISLAND_ENTRANCE", 13, 39, "LILYCOVE_CITY_HARBOR", 8, 11),
    # os andares da Trainer Hill mudam a cada visita e não estão no app: a porta leva ao topo
    ("TRAINER_HILL_ENTRANCE", 9, 1, "TRAINER_HILL_ROOF", 9, 5), ("TRAINER_HILL_ROOF", 15, 5, "TRAINER_HILL_ENTRANCE", 17, 8),
]
_ILHAS = [f"{n}_ISLAND_HARBOR" for n in ("ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN")]
_KANTO = [
    *[(a, 8, 6, b, 8, 5) for a in _ILHAS for b in _ILHAS if a != b],
    *[("VERMILION_CITY", 24, 33, b, 8, 5) for b in [*_ILHAS, "NAVEL_ROCK_HARBOR", "BIRTH_ISLAND_HARBOR"]],
    *[(a, 8, 6, "VERMILION_CITY", 23, 32) for a in [*_ILHAS, "NAVEL_ROCK_HARBOR", "BIRTH_ISLAND_HARBOR"]],
]
_JOHTO = [("FAST_SHIP_1F", 25, 1, "VERMILION_PORT", 7, 17), ("FAST_SHIP_1F", 25, 1, "OLIVINE_PORT", 7, 23)]
VIAGENS = {"emerald": _HOENN + _EMERALD, "ruby": _HOENN + _torre("BATTLE_TOWER_OUTSIDE", 19, 24, 19, 23), "firered": _KANTO, "gold": _JOHTO}
VIAGENS |= {"sapphire": VIAGENS["ruby"], "leafgreen": _KANTO, "silver": _JOHTO, "crystal": _JOHTO}


def _pecas(casas):
    """Separa as casas em manchas que se encostam."""
    casas = set(casas)
    while casas:
        fila, peca = [casas.pop()], []
        while fila:
            x, y = fila.pop()
            peca.append((x, y))
            for v in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if v in casas:
                    casas.remove(v)
                    fila.append(v)
        yield peca


def _meio(casas):
    """A casa mais perto do centro da mancha."""
    mx, my = (sum(c[i] for c in casas) / len(casas) for i in (0, 1))
    return min(casas, key=lambda c: ((c[0] - mx) ** 2 + (c[1] - my) ** 2, c))


def _andar(destino):
    """Número do andar, para a lista do elevador sair em ordem: B1F é -1."""
    m = re.search(r"_(B?)(\d+)F$", destino[0])
    return (int(m[2]) * (-1 if m[1] else 1) if m else 0, destino[0])


def _pontos(m):
    """Casas com personagem, placa ou porta."""
    if "objetos" in m:
        return [(o["x"], o["y"]) for o in m["objetos"] + m["placas"]] + [w[:2] for w in m["_warps"]]
    return [(o["x"], o["y"]) for k in ("object_events", "bg_events", "warp_events") for o in m[k]]


def setas(mundo):
    """[(mapa, x, y, destino, [x, y])]"""
    mapas, saida = mundo.mapas, []
    for a, x, y, b, cx, cy in VIAGENS.get(JOGO, []):
        a, b = f"MAP_{a}", f"MAP_{b}"
        assert (x, y) in _pontos(mapas[a]), f"{a}: nada em {x}, {y}"
        saida.append((a, x, y, b, [cx, cy]))
    for a, destinos in mundo.script_warp.items():  # cabines: o painel escolhe o andar
        if a.endswith("_ELEVATOR"):
            p = (mapas[a].get("placas") or mapas[a].get("bg_events"))[0]
            saida += [(a, p["x"], p["y"], d, [x, y]) for d, x, y, *_ in sorted(destinos, key=_andar)]
    for a, l in getattr(getattr(mundo, "G", None), "BURACOS", {}).items():
        vistos = set()
        for x, y, (b, *sai) in l:
            if (b, *sai) not in vistos:
                vistos.add((b, *sai))
                saida.append((a, x, y, b, sai))
    if hasattr(mundo, "buraco"):
        saida += _chao(mundo)
    return saida


def _chao(mundo):
    """Buracos e mergulho da terceira geração, pelo tipo de chão. Uma seta por mancha."""
    saida = []

    def casas(mid, quais):
        g = mundo.mapa(mid)
        return [(i % g.w, i // g.w) for i in range(len(g.comp)) if quais(g, i)]

    def livre(mid, x, y):
        g = mundo.mapa(mid)
        return 0 <= x < g.w and 0 <= y < g.h and not g.solido[y * g.w + x]

    def sobe(g, i):
        return not g.solido[i] and g.comp[i] not in mundo.SEM_SUBIR

    def desce(g, i):
        return g.comp[i] in mundo.MERGULHO

    for a, b in mundo.buraco.items():  # cai na mesma casa do andar de baixo
        for peca in _pecas(casas(a, lambda g, i: g.comp[i] in mundo.BURACO)):
            boas = [c for c in peca if livre(b, *c)]
            if boas:
                x, y = _meio(boas)
                saida.append((a, x, y, b, [x, y]))
    for a in mundo.usados:  # rotas: desce e sobe na mesma casa
        for k in mundo.mapas[a]["connections"]:
            if k["direction"] == "dive" and k["map"] in mundo.usados:
                b = k["map"]
                fundo = set(casas(b, sobe))
                for peca in _pecas(casas(a, desce)):
                    boas = [c for c in peca if c in fundo]
                    if boas:
                        x, y = _meio(boas)
                        saida += [(a, x, y, b, [x, y]), (b, x, y, a, [x, y])]
    for a, (b, cx, cy) in mundo.dive_warp.items():
        if a not in mundo.usados or b not in mundo.usados:
            continue
        sub = mundo.mapas[a]["map_type"] == "MAP_TYPE_UNDERWATER"
        boas = casas(a, sobe if sub else desce)
        if not boas:
            continue
        volta = mundo.dive_warp.get(b)
        alvo = volta[1:] if volta and volta[0] == a else _meio(boas)
        x, y = min(boas, key=lambda c: (abs(c[0] - alvo[0]) + abs(c[1] - alvo[1]), c))
        saida.append((a, x, y, b, [cx, cy]))
    return saida
