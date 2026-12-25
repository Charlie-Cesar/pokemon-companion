"""Mapas da primeira geração: blocos, colisão, passagens e objetos, lidos de pokered e pokeyellow."""
import re
from collections import defaultdict

from PIL import Image

from asm import Fonte, num, tela_cgb
from comum import FONTE, J, titulo

FONTES = {v: Fonte(FONTE / pasta, define) for v, (pasta, define) in J.FONTES.items()}
F = FONTES[J.VERSAO]
AGUA, FRENTE_BALCAO = {0x14, 0x32, 0x48}, {}

tamanho_blocos = {a: (num(w), num(h)) for a, w, h in F.macro("constants/map_constants.asm", "map_const")}
ORDEM = [a for a, *_ in F.macro("constants/map_constants.asm", "map_const")]


def incbins(rel, sufixo):
    """{rótulo sem sufixo: arquivo}; vários rótulos podem apontar para o mesmo INCBIN."""
    saida, espera = {}, []
    for l in F.ler(rel).splitlines():
        m = re.match(rf"(\w+){sufixo}::?\s*(?:INCBIN \"([^\"]+)\")?", l)
        if m:
            espera.append(m.group(1))
            if m.group(2):
                saida |= dict.fromkeys(espera, m.group(2))
                espera = []
        elif l.strip():
            espera = []
    return saida


BLK = incbins("maps.asm", "_Blocks")
GFX, BST = incbins("gfx/tilesets.asm", "_GFX"), incbins("gfx/tilesets.asm", "_Block")
TILESETS = {}  # constante -> dados
_colisao, _espera = {}, []
for _l in F.ler("data/tilesets/collision_tile_ids.asm").splitlines():
    _m = re.match(r"(\w+)_Coll::", _l)
    if _m:
        _espera.append(_m.group(1))
    _m = re.match(r"\s+coll_tiles\s*(.*)", _l)
    if _m and _espera:
        _colisao |= dict.fromkeys(_espera, {num(x) for x in _m.group(1).split(",") if x.strip()})
        _espera = []
_consts = re.findall(r"^\s*const (\w+)", F.ler("constants/tileset_constants.asm"), re.M)
for _c, _a in zip(_consts, F.macro("data/tilesets/tileset_headers.asm", "tileset")):
    TILESETS[_c] = {"nome": _a[0], "balcao": {num(x) for x in _a[1:4] if x != "-1"}, "grama": num(_a[4]) if _a[4] != "-1" else None, "livre": _colisao[_a[0]],
                    "blocos": (F.pasta / BST[_a[0]]).read_bytes(), "png": F.pasta / GFX[_a[0]].replace(".2bpp", ".png")}
COM_AGUA = set(re.findall(r"db (\w+)", F.ler("data/tilesets/water_tilesets.asm"))) - {"-1"}
PARES = {"terra": defaultdict(set), "agua": defaultdict(set)}
for _k, _r in (("terra", "TilePairCollisionsLand"), ("agua", "TilePairCollisionsWater")):
    for _t, _a, _b in re.findall(r"db (\w+), (\$\w+), (\$\w+)", F.rotulos("data/tilesets/pair_collision_tile_ids.asm")[_r]):
        PARES[_k][_t] |= {(num(_a), num(_b)), (num(_b), num(_a))}
_DIR = {"UP": (0, -1), "DOWN": (0, 1), "LEFT": (-1, 0), "RIGHT": (1, 0)}
DEGRAUS = {(_DIR[a], num(b), num(c)) for a, b, c in re.findall(r"db SPRITE_FACING_(\w+),\s*(\$\w+),\s*(\$\w+)", F.ler("data/tilesets/ledge_tiles.asm"))}

# ---------------------------------------------------------------- mapas
_nomes = dict(re.findall(r'(\w+Name):\s*db "([^"@]*)@"', F.ler("data/maps/names.asm")))
_externos = [a[2] for a in F.macro("data/maps/town_map_entries.asm", "outdoor_map")]
_grupos = {a[0]: a[3] for a in F.macro("data/maps/town_map_entries.asm", "indoor_map")}
_secao, _abertos = {}, []
for _l in F.ler("constants/map_constants.asm").splitlines():
    _m = re.match(r"\s*map_const (\w+)", _l)
    if _m:
        if len(_secao) < len(_externos):
            _secao[_m.group(1)] = _nomes[_externos[len(_secao)]]
        else:
            _abertos.append(_m.group(1))
    _m = re.match(r"\s*end_indoor_group (\w+)", _l)
    if _m:
        _secao |= dict.fromkeys(_abertos, _nomes[_grupos[_m.group(1)]])
        _abertos = []
_desligados = {n for n, e in F.macro("data/maps/toggleable_objects.asm", "toggle_object_state") if e == "OFF"}
NOMES_ESPECIES = {}


def _curto(mid, nome, secao):
    if mid in J.CURTO:
        return J.CURTO[mid]
    s = re.sub(r"(?<=[a-z])(?=[A-Z0-9])|(?<=[0-9][RF])(?=[A-Z])|(?<=[0-9])(?=[A-Z][a-z])|(?<=SS)(?=[A-Z][a-z])", " ", nome).replace("Pokecenter", "Pokémon Center").replace("Pokemon", "Pokémon")
    a, b = s.split(), re.sub(r"[.']", "", secao).split()
    while a and b and a[0].lower() == b[0].lower():
        a, b = a[1:], b[1:]
    return re.sub(r"^House$", "Casa", " ".join(a))


mapas, layouts, secoes, _id_nome = {}, {}, {}, {}
for _arq in sorted((F.pasta / "data/maps/headers").glob("*.asm")):
    _rel = f"data/maps/headers/{_arq.name}"
    _nome, _id, _ts, *_ = F.macro(_rel, "map_header")[0]
    if J.FORA.search(_id) or _nome.endswith("Copy"):
        continue
    _s = J.SECAO.get(_id) or J.LUGAR.get(_secao[_id]) or titulo(_secao[_id])
    secoes[_s] = _s
    _o = f"data/maps/objects/{_nome}.asm"
    _cs = re.findall(r"const_export (\w+)", F.ler(_o))
    objs = []
    for _n, _a in enumerate(F.macro(_o, "object_event")):
        objs.append({"x": num(_a[0]), "y": num(_a[1]), "sprite": _a[2], "text": _a[5], "extra": _a[6:], "const": _cs[_n] if _n < len(_cs) else None, "off": _n < len(_cs) and _cs[_n] in _desligados})
    _w, _h = tamanho_blocos[_id]
    mapas["MAP_" + _id] = {
        "id": "MAP_" + _id, "name": _nome, "curto": _curto(_id, _nome, _s), "region_map_section": _s, "layout": "MAP_" + _id, "tileset": _ts,
        "connections": [{"direction": {"north": "up", "south": "down", "west": "left", "east": "right"}[a[0]], "map": "MAP_" + a[2], "offset": num(a[3]) * 2} for a in F.macro(_rel, "connection")],
        "_warps": [(num(a[0]), num(a[1]), a[2], num(a[3])) for a in F.macro(_o, "warp_event")], "objetos": objs,
        "placas": [{"x": num(a[0]), "y": num(a[1]), "text": a[2]} for a in F.macro(_o, "bg_event")],
        "requires_flash": _id.startswith("ROCK_TUNNEL_") and "POKE" not in _id,
    }
    layouts["MAP_" + _id] = {"width": _w * 2, "height": _h * 2}
usados = [f"MAP_{m}" for m in ORDEM if f"MAP_{m}" in mapas]
EXTERNOS = [m for m in usados if ORDEM.index(m[4:]) < len(_externos)]

# LAST_MAP é a rua de onde se entrou: procura a rua que tem a porta certa
for _mid in usados:
    _m = mapas[_mid]
    _m["warp_events"] = []
    for _x, _y, _d, _n in _m["_warps"]:
        if _d == "LAST_MAP":
            certas = [(e, _n) for e in EXTERNOS if len(mapas[e]["_warps"]) >= _n and mapas[e]["_warps"][_n - 1][2].removesuffix("_COPY") == _mid[4:]]
            if not certas:  # o número da porta não existe na rua: vale a porta que traz até aqui
                certas = [(e, k) for e in EXTERNOS for k, w in enumerate(mapas[e]["_warps"], 1) if w[2].removesuffix("_COPY") == _mid[4:]]
            if _mid == "MAP_ROUTE_22_GATE":  # o script troca a rua de saída conforme a altura
                certas = [("MAP_ROUTE_23" if _y == 0 else "MAP_ROUTE_22", _n)]
            _d, _n = certas[0] if certas else (None, _n)
            _d = _d and _d[4:]
        if _d and "MAP_" + _d in mapas:
            _m["warp_events"].append({"x": _x, "y": _y, "dest_map": "MAP_" + _d, "n": _n})
        else:
            _m["warp_events"].append({"x": _x, "y": _y, "dest_map": "FORA", "n": _n})


def script(mid):
    p = F.pasta / f"scripts/{mapas[mid]['name']}.asm"
    return F.ler(f"scripts/{p.name}") if p.exists() else ""


def _setas(mid):
    """{(x, y): (dx, dy)} das casas com setas que fazem girar. As listas são lidas de trás para a frente."""
    t = script(mid)
    movs = {}
    for r, corpo in re.findall(r"^(\w+ArrowMovement\d+):\n((?:\s+db PAD_\w+, \d+\n)+)", t, re.M):
        movs[r] = [(d, int(n)) for d, n in re.findall(r"PAD_(\w+), (\d+)", corpo)]
    return {(int(x), int(y)): (sum(_DIR[d][0] * n for d, n in movs[r]), sum(_DIR[d][1] * n for d, n in movs[r])) for x, y, r in re.findall(r"map_coord_movement\s+(\d+),\s*(\d+), (\w+ArrowMovement\d+)", t)}


def blocos(mid):
    w, h = layouts[mid]["width"] // 2, layouts[mid]["height"] // 2
    b = list((F.pasta / BLK[mapas[mid]["name"]]).read_bytes())
    return w, h, (b + [b[-1]] * (w * h))[: w * h]


class Mapa:
    def __init__(self, mid):
        m = self.m = mapas[mid]
        ts = self.ts = TILESETS[m["tileset"]]
        lw, lh, bl = blocos(mid)
        self.w, self.h = lw * 2, lh * 2
        n = self.w * self.h
        com_agua = m["tileset"] in COM_AGUA
        molhado = AGUA if m["tileset"] != "SHIP_PORT" else {0x14}
        # a casa pisada é definida pelo ladrilho de baixo à esquerda de cada quarto do bloco
        self.pe = [ts["blocos"][bl[i // self.w // 2 * lw + i % self.w // 2] * 16 + (i // self.w % 2 * 2 + 1) * 4 + i % 2 * 2 if self.w % 2 == 0 else 0] for i in range(n)]
        self.livre = [t in ts["livre"] for t in self.pe]
        self.agua = [com_agua and t in molhado and t not in ts["livre"] for t in self.pe]
        self.balcao = {i for i, t in enumerate(self.pe) if t in ts["balcao"]}
        self.obst, self.warps, self.leva = defaultdict(list), {}, {}
        for i, t in enumerate(self.pe):
            if (m["tileset"], t) in (("OVERWORLD", 0x3D), ("GYM", 0x50)):
                self.livre[i] = True
                self.obst[i].append("Cut")
        for regra, (hab, ids) in J.PORTAS.items():
            if re.search(regra, mid[4:]):
                self._portas(re.findall(r"lb bc, +(\d+), +(\d+)\n", script(mid)) if mid != "MAP_ROCKET_HIDEOUT_B1F" else [("8", "12")], hab, ids, bl, lw)
        if mid == "MAP_CINNABAR_GYM":
            self._portas([(y, x) for x, y in re.findall(r"gym_gate_coord (\d+), (\d+)", F.ler("engine/events/hidden_events/cinnabar_gym_quiz.asm"))], None, J.PORTAS_CINNABAR, bl, lw)
        for o in m["objetos"]:
            if o["sprite"] in J.OBSTACULO and not o["off"]:
                self.obst[o["y"] * self.w + o["x"]].append(J.OBSTACULO[o["sprite"]])
        for passa, hab in [J.BARREIRAS[mid[4:]]] if mid[4:] in J.BARREIRAS else J.BARREIRAS_LINHA.get(mid[4:], []):
            for i in range(n):
                if passa(i % self.w, i // self.w):
                    self.obst[i].append(hab)
        for w in m["warp_events"]:
            if w["dest_map"] in mapas:
                ds = mapas[w["dest_map"]]["_warps"]
                if w["n"] <= len(ds):
                    self.warps[w["y"] * self.w + w["x"]] = (w["dest_map"], ds[w["n"] - 1][0], ds[w["n"] - 1][1])
        for (x, y), (dx, dy) in _setas(mid).items():
            self.leva[y * self.w + x] = (y + dy) * self.w + x + dx
        for x, y, destino in BURACOS.get(mid, ()):
            self.warps[y * self.w + x] = destino

    def da_para_pescar(self):
        """Há um lago de verdade encostado em chão. Uma casa solta de água é estátua de ginásio, onde o jogo deixa pescar por engano."""
        visto, w = set(), self.w
        viz = lambda a: [a + d for d in (-1, 1, -w, w) if 0 <= a + d < len(self.agua) and abs((a + d) % w - a % w) <= 1]
        for i, molhada in enumerate(self.agua):
            if not molhada or i in visto:
                continue
            lago, margem, fila = 0, False, [i]
            visto.add(i)
            while fila:
                a = fila.pop()
                lago += 1
                for b in viz(a):
                    margem |= self.livre[b]
                    if self.agua[b] and b not in visto:
                        visto.add(b)
                        fila.append(b)
            if margem and lago > 2:
                return True
        return False

    def _portas(self, lugares, hab, ids, bl, lw):
        for by, bx in {(int(a), int(b)) for a, b in lugares}:
            if by * lw + bx >= len(bl):
                continue
            for k in range(4):
                i = (by * 2 + k // 2) * self.w + bx * 2 + k % 2
                possiveis = {self.ts["blocos"][b * 16 + (k // 2 * 2 + 1) * 4 + k % 2 * 2] in self.ts["livre"] for b in (*ids, bl[by * lw + bx])}
                if possiveis == {True, False}:
                    self.livre[i] = True
                    if hab:
                        self.obst[i].append(hab)

    def sai(self, i, d):
        return True

    def pula(self, i, d):
        x, y = i % self.w + d[0], i // self.w + d[1]
        return self.m["tileset"] == "OVERWORLD" and 0 <= x < self.w and 0 <= y < self.h and (d, self.pe[i], self.pe[y * self.w + x]) in DEGRAUS

    def entra(self, i, j, d, agua, tem):
        """Diferença de altura entre dois ladrilhos do mesmo mapa."""
        return i is None or (self.pe[i], self.pe[j]) not in PARES["agua" if agua else "terra"][self.m["tileset"]]


# buracos no chão: (x, y) -> andar de baixo
_quedas = defaultdict(list)
for _a, _b in zip(re.findall(r"db (\w+), +\d+", F.rotulos("data/maps/special_warps.asm")["DungeonWarpList"]), re.findall(r"fly_warp (\w+), +(\d+), +(\d+)", F.rotulos("data/maps/special_warps.asm")["DungeonWarpData"])):
    assert _a == _b[0]
    _quedas[_a].append((int(_b[1]), int(_b[2])))
BURACOS = {}
for _mid, _rot in {"SEAFOAM_ISLANDS_1F": "Seafoam1HolesCoords", "SEAFOAM_ISLANDS_B1F": "Seafoam2HolesCoords", "SEAFOAM_ISLANDS_B2F": "Seafoam3HolesCoords", "SEAFOAM_ISLANDS_B3F": "Seafoam4HolesCoords"}.items():
    _t = script("MAP_" + _mid)
    _baixo = re.search(r"ld a, (\w+)\n\s*ld \[wDungeonWarpDestinationMap\]", _t).group(1)
    _cs = re.findall(r"dbmapcoord +(\d+), +(\d+)", _t.split(_rot + ":")[1].split("db -1")[0])
    BURACOS["MAP_" + _mid] = [(int(x), int(y), ("MAP_" + _baixo, *q)) for (x, y), q in zip(_cs, _quedas[_baixo], strict=True)]
BURACOS["MAP_POKEMON_MANSION_3F"] = [(16, 14, ("MAP_POKEMON_MANSION_1F", 16, 14)), (17, 14, ("MAP_POKEMON_MANSION_1F", 16, 14)), (19, 14, ("MAP_POKEMON_MANSION_2F", 18, 14))]
BURACOS["MAP_VICTORY_ROAD_3F"] = [(23, 15, ("MAP_VICTORY_ROAD_2F", *_quedas["VICTORY_ROAD_2F"][0]))]

_mapas = {}


def mapa(mid):
    if mid not in _mapas:
        _mapas[mid] = Mapa(mid)
    return _mapas[mid]


# elevadores: da cabine para cada andar
script_warp = defaultdict(set)
for _c, _hab in J.CABINES.items():
    _corpo = script("MAP_" + _c).split("WarpMaps:\n")[1].split(".End")[0]
    for _n, _m in re.findall(r"db (\d+), (\w+)", _corpo):
        _x, _y, *_ = mapas["MAP_" + _m]["_warps"][int(_n)]
        script_warp["MAP_" + _c].add(("MAP_" + _m, _x, _y, *([_hab] if _hab else [])))


def pontos(mid):
    """Casas com itens no chão e escondidos, para o teste de alcance."""
    m = mapas[mid]
    return [("item", o["x"], o["y"], o["extra"][0]) for o in m["objetos"] if o["extra"] and o["extra"][0] != "0" and not o["extra"][0].startswith("OPP_")] + [("escondido", x, y, i) for x, y, i in escondidos.get(mid, [])]


escondidos, _atual = defaultdict(list), None  # itens escondidos no chão
for _l in F.ler("data/events/hidden_events.asm").splitlines():
    _m = re.match(r"\s*hidden_events_for (\w+)", _l)
    _atual = _m.group(1) if _m else _atual
    _m = re.match(r"\s*hidden_event +(\d+), +(\d+), +HiddenItems, +(\w+)", _l)
    if _m and "MAP_" + _atual in mapas:
        escondidos["MAP_" + _atual].append((int(_m.group(1)), int(_m.group(2)), _m.group(3)))


# ---------------------------------------------------------------- desenho
CORES = {}  # do Super Game Boy no Red e no Blue; do Game Boy Color no Yellow, que já tem as duas
for _n, _l in re.findall(r"^\s*RGB (.*?)\s*;\s*(PAL_\w+)", (F.pasta / "data/sgb/sgb_palettes.asm").read_text(encoding="utf8").split("CGBBasePalettes:")[-1], re.M):
    _v = [int(x) for x in _n.replace(" ", "").split(",")]
    CORES.setdefault(_l, [tela_cgb(*_v[i:i + 3]) if J.VERSAO == "Yellow" else tuple(x * 255 // 31 for x in _v[i:i + 3]) for i in range(0, 12, 3)])  # as repetidas são logotipos e o caça-níqueis de cada versão
CIDADES = ["PAL_PALLET", "PAL_VIRIDIAN", "PAL_PEWTER", "PAL_CERULEAN", "PAL_LAVENDER", "PAL_VERMILION", "PAL_CELADON", "PAL_FUCHSIA", "PAL_CINNABAR", "PAL_INDIGO", "PAL_SAFFRON"]


def rua_de(mid):
    """A rua por onde se entra num lugar fechado."""
    visto, fila = {mid}, [mid]
    while fila:
        m = fila.pop(0)
        if m in EXTERNOS:
            return m
        for w in mapas[m]["warp_events"]:
            if w["dest_map"] in mapas and w["dest_map"] not in visto:
                visto.add(w["dest_map"])
                fila.append(w["dest_map"])
    return EXTERNOS[0]


def paleta(mid):
    """Mesma escolha do jogo no Super Game Boy (SetPal_Overworld)."""
    curto = mid[4:]
    if mapas[mid]["tileset"] == "CEMETERY":
        return "PAL_GRAYMON"
    if mapas[mid]["tileset"] == "CAVERN" or curto.startswith("CERULEAN_CAVE") or curto == "BRUNOS_ROOM":
        return "PAL_CAVE"
    if curto == "LORELEIS_ROOM":
        return "PAL_PALLET"
    n = EXTERNOS.index(rua_de(mid))
    return CIDADES[n] if n < len(CIDADES) else "PAL_ROUTE"


_ladrilhos = {}


def tons(caminho):
    """PNG cinza do jogo -> imagem indexada: 0 é o tom mais claro."""
    return Image.open(caminho).convert("L").point([3 - (v + 42) // 85 for v in range(256)])


def desenhar(mid):
    ts = TILESETS[mapas[mid]["tileset"]]
    lw, lh, bl = blocos(mid)
    if ts["nome"] not in _ladrilhos:
        im = tons(ts["png"])
        _ladrilhos[ts["nome"]] = [im.crop((x, y, x + 8, y + 8)) for y in range(0, im.height, 8) for x in range(0, im.width, 8)]
    tiles, prontos, saida = _ladrilhos[ts["nome"]], {}, Image.new("P", (lw * 32, lh * 32))
    for i, b in enumerate(bl):
        if b not in prontos:
            prontos[b] = q = Image.new("L", (32, 32))
            for k, t in enumerate(ts["blocos"][b * 16:b * 16 + 16]):
                if t < len(tiles):
                    q.paste(tiles[t], (k % 4 * 8, k // 4 * 8))
        saida.paste(prontos[b], (i % lw * 32, i // lw * 32))
    saida.putpalette([c for cor in CORES[paleta(mid)] for c in cor])
    return saida
