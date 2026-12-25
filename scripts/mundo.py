"""Anda pelo jogo inteiro para descobrir o que é preciso para alcançar cada lugar.

Usa colisão, altura, comportamento do terreno, passagens e scripts da decompilação. Personagens não contam
como obstáculo (muitos somem com a história); árvores, pedras e Kecleon contam.
"""
import re
import struct
from collections import Counter, defaultdict, deque

import alcance
from alcance import antes
from comum import BASE, J, ler, ler_json

HABILIDADES, FORA, MARE, LIGACOES, LIGACOES_DIVE = J.HABILIDADES, J.FORA, J.MARE, J.LIGACOES, J.LIGACOES_DIVE

layouts = {l["id"]: l for l in ler_json("data/layouts/layouts.json")["layouts"] if "id" in l}
mapas = {}
for _arq in sorted((BASE / "data/maps").glob("*/map.json")):
    _m = ler_json(_arq.relative_to(BASE))
    # alguns mapas não têm eventos próprios (usam os de outro mapa)
    mapas[_m["id"]] = {"object_events": [], "bg_events": [], "coord_events": [], "warp_events": [], **_m, "connections": _m.get("connections") or []}
for _m in mapas.values():
    _m["object_events"] = [o for o in _m["object_events"] if o.get("type") != "clone"]  # cópias de personagens do mapa vizinho
    for _c in _m["connections"]:
        _c["map"] = J.CONEXAO_TROCADA.get(_c["map"], _c["map"])
usados = [m for m in mapas if not FORA.search(m)]

for _id, _lay in J.LAYOUTS:
    mapas[_id]["layout"] = _lay
for _b, _a in MARE.items():
    mapas[_a]["warp_events"] = [{**w, "dest_map": MARE.get(w["dest_map"], w["dest_map"])} for w in mapas[_b]["warp_events"]]
MB = {}
_mb = ler("include/constants/metatile_behaviors.h")
if "enum" in _mb:
    for _l in _mb.split("enum")[1].split("{")[1].split("}")[0].splitlines():
        _x = re.match(r"\s*(MB_\w+)", _l)
        if _x:
            MB[_x.group(1)] = len(MB)
else:
    MB = {n: int(v, 16) for n, v in re.findall(r"#define (MB_\w+)\s+(0x\w+)", _mb)}
SURF = {MB[n] for n in re.findall(r"\[(MB_\w+)\]\s*=[^,\n]*(?:TILE_FLAG_SURFABLE|TRUE)", ler("src/metatile_behavior.c"))}


def mbs(*nomes):
    """Nem todo terreno existe em todos os jogos."""
    return {MB[n] for n in nomes if n in MB}


MERGULHO = mbs("MB_INTERIOR_DEEP_WATER", "MB_DEEP_WATER", "MB_SOOTOPOLIS_DEEP_WATER")
SEM_SUBIR = mbs("MB_NO_SURFACING", "MB_SEAWEED_NO_SURFACING")
N, S, O, L = (0, -1), (0, 1), (-1, 0), (1, 0)
PULO = {MB["MB_JUMP_EAST"]: L, MB["MB_JUMP_WEST"]: O, MB["MB_JUMP_NORTH"]: N, MB["MB_JUMP_SOUTH"]: S}
FORCADO = {MB[f"MB_{a}"]: d for a, d in (("EASTWARD_CURRENT", L), ("WESTWARD_CURRENT", O), ("NORTHWARD_CURRENT", N), ("SOUTHWARD_CURRENT", S),
           ("WALK_EAST", L), ("WALK_WEST", O), ("WALK_NORTH", N), ("WALK_SOUTH", S), ("SLIDE_EAST", L), ("SLIDE_WEST", O), ("SLIDE_NORTH", N), ("SLIDE_SOUTH", S))}
BLOQUEIA = {MB["MB_IMPASSABLE_" + k]: v for k, v in {"EAST": {L}, "WEST": {O}, "NORTH": {N}, "SOUTH": {S}, "NORTHEAST": {N, L}, "NORTHWEST": {N, O},
            "SOUTHEAST": {S, L}, "SOUTHWEST": {S, O}, "SOUTH_AND_NORTH": {N, S}, "WEST_AND_EAST": {O, L}}.items() if "MB_IMPASSABLE_" + k in MB}
BURACO = mbs("MB_CRACKED_FLOOR", "MB_CRACKED_FLOOR_HOLE", "MB_MT_PYRE_HOLE", "MB_CRACKED_ICE", "MB_THIN_ICE")
GIRA = {MB[f"MB_SPIN_{a}"]: d for a, d in (("RIGHT", L), ("LEFT", O), ("UP", N), ("DOWN", S)) if f"MB_SPIN_{a}" in MB}  # setas do Rocket Hideout e do ginásio de Viridian
TRILHO = mbs("MB_BUMPY_SLOPE", "MB_ISOLATED_VERTICAL_RAIL", "MB_ISOLATED_HORIZONTAL_RAIL", "MB_VERTICAL_RAIL", "MB_HORIZONTAL_RAIL")


def oposto(d):
    return (-d[0], -d[1])


_pastas = {p.name.replace("_", ""): p.name for p in (BASE / "data/tilesets").glob("*/*")}


def pasta_tileset(nome):
    return _pastas[nome.replace("gTileset_", "").lower()]


_atrib = {}


def atributos(nome, tipo):
    if nome not in _atrib:
        b = (BASE / "data/tilesets" / tipo / pasta_tileset(nome) / "metatile_attributes.bin").read_bytes()
        n = len((BASE / "data/tilesets" / tipo / pasta_tileset(nome) / "metatiles.bin").read_bytes()) // 16
        _atrib[nome] = struct.unpack(f"<{n}{'H' if len(b) == n * 2 else 'I'}", b)
    return _atrib[nome]


def portas_abertas(mid):
    """Casas que um script do mapa abre (porta com chave, interruptor): {(x, y): [o que abre, ou None; se o script também fecha]}"""
    regra = next((r for r in J.PORTAS if re.search(r, mid)), None)
    if regra is None:
        return {}
    libera, arquivo, rotulo = J.PORTAS[regra]
    t = ler(arquivo or f"data/maps/{mapas[mid]['name']}/scripts.inc")
    abertas = {}
    for nome, corpo in re.findall(r"^(\w+)::\n(.*?)(?=^\w+::|\Z)", t, re.M | re.S):
        if re.search(rotulo(mid), nome):
            for x, y, v in re.findall(r"setmetatile\s+(\d+),\s+(\d+),\s+\w+,\s+(\w+)", corpo):
                abertas.setdefault((int(x), int(y)), [libera, False])[1] |= v in ("1", "TRUE")
    return abertas


class Mapa:
    def __init__(self, mid):
        m = self.m = mapas[mid]
        l = self.l = layouts[m["layout"]]
        self.w, self.h = l["width"], l["height"]
        n = self.w * self.h
        self.blocos = struct.unpack(f"<{n}H", (BASE / l["blockdata_filepath"]).read_bytes()[: n * 2])
        pa, sa = atributos(l["primary_tileset"], "primary"), atributos(l["secondary_tileset"], "secondary")
        self.comp = [(pa[b & 0x3FF] if b & 0x3FF < J.PRIMARIOS else sa[(b & 0x3FF) - J.PRIMARIOS]) & 0xFF for b in self.blocos]
        self.solido = [bool(b >> 10 & 3) for b in self.blocos]
        self.alt = [b >> 12 for b in self.blocos]
        self.warps = {}
        for w in m["warp_events"]:
            if w["dest_map"] in mapas:
                self.warps[w["y"] * self.w + w["x"]] = (w["dest_map"], int(w["dest_warp_id"]))
        self.obst = {}
        for o in m["object_events"]:
            if o["graphics_id"] in J.OBSTACULO:
                self.obst[o["y"] * self.w + o["x"]] = J.OBSTACULO[o["graphics_id"]]
        for c in m["coord_events"] + m["object_events"]:
            for em, gatilho, libera in J.BARREIRAS:
                if re.search(em, mid) and re.search(gatilho, c.get("script", "")):
                    self.obst[c["y"] * self.w + c["x"]] = libera
        for (x, y), (libera, fecha) in portas_abertas(mid).items():
            i = y * self.w + x
            if self.solido[i] and (not fecha or libera in (None, "Interruptores")) or not self.solido[i] and fecha:
                self.solido[i] = False
                if libera:
                    self.obst[i] = libera


_mapas = {}


def mapa(mid):
    if mid not in _mapas:
        _mapas[mid] = Mapa(mid)
    return _mapas[mid]


# passagens feitas por script: barcos, elevadores, mergulhos especiais, buracos
script_warp, dive_warp, buraco = defaultdict(set), {}, {}
for _mid in usados:
    _p = BASE / f"data/maps/{mapas[_mid]['name']}/scripts.inc"
    if not _p.exists():
        continue
    _t = ler(_p.relative_to(BASE))
    for _cmd, _d, _x, _y in re.findall(r"^\s*(warp\w*|setdivewarp|setdynamicwarp|setwarp)\s+(MAP_\w+)(?:,\s*255)?,\s*(\d+),\s*(\d+)", _t, re.M):
        if FORA.search(_d) or _d not in mapas:
            continue
        if _cmd == "setdivewarp":
            dive_warp[_mid] = (_d, int(_x), int(_y))
        elif _cmd == "setdynamicwarp" and _mid in J.CABINES:
            script_warp[_mid].add((_d, int(_x), int(_y), *([J.CABINES[_mid]] if J.CABINES[_mid] else [])))
        elif J.SERVE.search(_d) or _d == _mid and "GYM" in _d:
            script_warp[_mid].add((_d, int(_x), int(_y)))
    for _d in re.findall(r"^\s*(?:setholewarp|warphole)\s+(MAP_\w+)", _t, re.M):
        if _d in mapas:
            buraco[_mid] = _d
for _de, _para, _x, _y in LIGACOES + LIGACOES_DIVE:
    if _x is None:
        _w = mapas[_para]["warp_events"][_y]
        _x, _y = _w["x"], _w["y"]
    script_warp[_de].add((_para, _x, _y, *(["Dive"] if "UNDERWATER" in _para else J.EXIGE_LIGACAO.get((_de, _para), []))))
for _andares, (_x, _y), _hab in J.ELEVADORES:
    for _i in _andares:
        for _j in _andares:
            if _i != _j:
                script_warp[_i].add((_j, _x, _y, *([_hab] if _hab else [])))


def andar(tem, inicio=J.INICIO, pais=None):
    """Conjunto de casas {mapa: {índice}} alcançáveis com as habilidades dadas. pais, se dado, recebe de onde se veio."""
    tem, visto, fila, foi_script = set(tem), set(), deque(), set()
    atual = None

    def por(mid, i, alt, surf):
        e = (mid, i, alt, surf)
        if e not in visto:
            visto.add(e)
            fila.append(e)
            if pais is not None:
                pais[e] = atual

    def entrar(mid, x, y):
        """Chega por passagem: a altura é a da casa."""
        if FORA.search(mid):
            return
        g = mapa(mid)
        if 0 <= x < g.w and 0 <= y < g.h:
            i = y * g.w + x
            por(mid, i, 0 if g.solido[i] else g.alt[i], g.comp[i] in SURF)

    entrar(*inicio)
    while fila:
        mid, i, alt, surf = atual = fila.popleft()
        g = mapa(mid)
        x, y, c = i % g.w, i // g.w, g.comp[i]
        sub = g.m["map_type"] == "MAP_TYPE_UNDERWATER"
        if mid not in foi_script:
            foi_script.add(mid)
            for d, dx, dy, *hab in script_warp.get(mid, ()):
                if set(hab) <= tem:
                    entrar(d, dx, dy)
        if i in g.warps:
            d, n = g.warps[i]
            ws = mapas[d]["warp_events"]
            if n < len(ws):
                entrar(d, ws[n]["x"], ws[n]["y"])
        if c in BURACO and mid in buraco:
            entrar(buraco[mid], x, y)
        if "Dive" in tem and ((sub and c not in SEM_SUBIR) or (not sub and c in MERGULHO)):
            if mid in dive_warp:
                entrar(*dive_warp[mid])
            for k in g.m["connections"]:
                if k["direction"] == ("emerge" if sub else "dive"):
                    entrar(k["map"], x, y)
        if c == MB.get("MB_CRACKED_FLOOR_HOLE") or (c == MB.get("MB_CRACKED_FLOOR") and "Mach Bike" not in tem):
            continue
        for d in ([FORCADO[c]] if c in FORCADO else (N, S, O, L)):
            if d in BLOQUEIA.get(c, ()):
                continue
            nx, ny, dest, dm = x + d[0], y + d[1], g, mid
            if not (0 <= nx < g.w and 0 <= ny < g.h):
                lado = {N: "up", S: "down", O: "left", L: "right"}[d]
                for k in g.m["connections"]:
                    if k["direction"] != lado:
                        continue
                    o = mapa(k["map"])
                    tx, ty = (nx - k["offset"], o.h - 1 if d == N else 0) if d in (N, S) else (o.w - 1 if d == O else 0, ny - k["offset"])
                    if 0 <= tx < o.w and 0 <= ty < o.h:
                        nx, ny, dest, dm = tx, ty, o, k["map"]
                        break
                else:
                    continue
            j = ny * dest.w + nx
            nc = dest.comp[j]
            if nc in PULO:
                if PULO[nc] != d or not (0 <= nx + d[0] < dest.w and 0 <= ny + d[1] < dest.h):
                    continue
                j += d[1] * dest.w + d[0]
                if not dest.solido[j]:
                    por(dm, j, dest.alt[j], False)
                continue
            if dest.obst.get(j, None) not in (None, *tem):
                continue
            if dest.solido[j]:
                if j in dest.warps:
                    por(dm, j, 0, False)
                continue
            if oposto(d) in BLOQUEIA.get(nc, ()):
                continue
            agua = nc in SURF and not sub
            if agua and "Surf" not in tem:
                continue
            if nc == MB["MB_WATERFALL"] and d == N and "Waterfall" not in tem:
                continue
            if nc == MB.get("MB_MUDDY_SLOPE") and d == N and "Mach Bike" not in tem:
                continue
            if nc in TRILHO and "Acro Bike" not in tem:
                continue
            a = dest.alt[j]
            mudou_agua = agua != surf and not sub
            if not mudou_agua and alt != 0 and a not in (0, 15) and a != alt:
                continue
            if mudou_agua and not agua and a not in (0, 3, 15):
                continue
            if nc in GIRA:  # escorrega até uma parede, outra seta ou um ponto de parada
                e, k = GIRA[nc], j
                while True:
                    k += e[1] * dest.w + e[0]
                    if dest.solido[k]:
                        break
                    j = k
                    if dest.comp[k] == MB["MB_STOP_SPINNING"]:
                        break
                    e = GIRA.get(dest.comp[k], e)
            por(dm, j, alt if a == 15 else a, agua)
    saida = defaultdict(set)
    for mid, i, _, _ in visto:
        saida[mid].add(i)
    return saida


class Alcance(alcance.Alcance):
    andar, mapa, mare = staticmethod(andar), staticmethod(mapa), MARE
    balcao = staticmethod(lambda g, i: g.comp[i] == MB["MB_COUNTER"])


if __name__ == "__main__":
    a = Alcance()
    print("mapas alcançados", len(a.tudo), "de", len(usados), "| faltam:", [m[4:] for m in usados if m not in a.tudo])
    c, ruins = Counter(), []
    for mid in usados:
        m = mapas[mid]
        for o in [o for o in m["object_events"] if o["graphics_id"] in ("OBJ_EVENT_GFX_ITEM_BALL", "OBJ_EVENT_GFX_BERRY_TREE")] + [b for b in m["bg_events"] if b["type"] == "hidden_item"]:
            obrig, alt, exato = a.precisa(mid, o["x"], o["y"])
            if not exato:
                ruins.append(f"{m['name']}:{o.get('item') or o.get('script', '')[-28:]}({o['x']},{o['y']}) {obrig}")
            c[" + ".join(obrig) + (" | " + " ou ".join("+".join(x) for x in alt) if alt else "")] += 1
    for k, v in c.most_common():
        print(v, k or "nada")
    print("sem caminho exato:", len(ruins), *ruins, sep="\n  ")
