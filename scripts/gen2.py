"""Mapas da segunda geração: blocos, colisão, passagens e objetos, lidos de pokegold e pokecrystal."""
import re
from collections import defaultdict

from PIL import Image

from agua import da_para_pescar
from asm import Fonte, num, tela_cgb
from comum import FONTE, J, titulo

FONTES = {v: Fonte(FONTE / pasta, define) for v, (pasta, define) in J.FONTES.items()}
F = FONTES[J.VERSAO]


def tabela_mapas(f):
    """{MAPA: dados} de uma versão, sem os que o jogo não usa."""
    grupos, g = {}, 0
    tamanhos = {}
    for l in f.ler("constants/map_constants.asm").splitlines():
        if re.match(r"\s+newgroup", l):
            g += 1
        if m := re.match(r"\s+map_const (\w+),\s*(\w+),\s*(\w+)", l):
            tamanhos[m[1]], grupos[m[1]] = (num(m[2]), num(m[3])), g
    saida, atual, nomes = {}, None, {}
    for l in f.ler("data/maps/attributes.asm").splitlines():
        if m := re.match(r"\s+map_attributes (\w+), (\w+),", l):
            atual = m[2]
            nomes[m[1]] = atual
            saida[atual] = {"nome": m[1], "tamanho": tamanhos[atual], "grupo": grupos[atual], "ligacoes": []}
        elif m := re.match(r"\s+connection (\w+), \w+, (\w+), (-?\d+)", l):
            saida[atual]["ligacoes"].append((m[1], m[2], int(m[3])))
    for a in f.macro("data/maps/maps.asm", "map"):
        if len(a) == 8 and a[0] in nomes:
            saida[nomes[a[0]]] |= dict(zip(("tileset", "ambiente", "marco", "musica", "telefone", "luz", "pesca"), a[1:]))
    return {k: v for k, v in saida.items() if not J.FORA.search(k)}


MAPAS = {v: tabela_mapas(f) for v, f in FONTES.items()}
_m = MAPAS[J.VERSAO]
ORDEM = list(_m)

BLK, _espera = {}, []
for _l in F.ler("data/maps/blocks.asm").splitlines():
    if m := re.match(r"(\w+)_Blocks:", _l):
        _espera.append(m[1])
    elif m := re.match(r"\s*INCBIN \"([^\"]+)\"", _l):
        BLK |= dict.fromkeys(_espera, m[1])
        _espera = []

# ---------------------------------------------------------------- blocos e colisão
COLISAO = {n: num(v) for n, v in re.findall(r"DEF COLL_(\w+)\s+EQU (\$\w+)", F.ler("constants/collision_constants.asm"))}
CHAO = re.findall(r"^\s*db (LAND|WATER|WALL)_TILE", F.ler("data/collision/collision_permissions.asm"), re.M)
assert len(CHAO) == 256
TILESETS, _abertos = {}, {"GFX": [], "Meta": [], "Coll": []}
for _l in F.ler("gfx/tilesets.asm").splitlines():
    if m := re.match(r"Tileset(\w+?)(GFX|Meta|Coll)::", _l):
        _abertos[m[2]].append(m[1])
    elif m := re.match(r"\s*INC(?:BIN|LUDE) \"([^\"]+)\"", _l):
        for _k, _ns in _abertos.items():
            for _n in _ns:
                TILESETS.setdefault(_n, {})[_k] = m[1]
            _ns.clear()
_abertos = []
for _l in F.ler("gfx/tileset_palette_maps.asm").splitlines():
    if m := re.match(r"Tileset(\w+?)PalMap:", _l):
        _abertos.append(m[1])
    elif m := re.match(r"INCLUDE \"([^\"]+)\"", _l):
        for _n in _abertos:
            TILESETS.setdefault(_n, {})["Pal"] = m[1]
        _abertos = []
_nomes_ts = dict(zip(re.findall(r"^\s*const TILESET_(\w+)", F.ler("constants/tileset_constants.asm"), re.M), [a[0].removeprefix("Tileset") for a in F.macro("data/tilesets.asm", "tileset")][1:]))
PALETAS = ["GRAY", "RED", "GREEN", "WATER", "YELLOW", "BROWN", "ROOF", "TEXT"]


def tileset(const):
    ts = TILESETS[_nomes_ts[const.removeprefix("TILESET_")]]
    if "blocos" not in ts:
        ts["blocos"] = (F.pasta / ts["Meta"]).read_bytes()
        ts["colisao"] = [COLISAO[x] if x in COLISAO else int(x, 16) for a in F.macro(ts["Coll"], "tilecoll") for x in a]
        ts["png"] = F.pasta / re.sub(r"\.2bpp.*", ".png", ts["GFX"])
        cores = {"0": [], "1": []}
        for a in F.macro(ts["Pal"], "tilepal"):
            cores[a[0]] += [PALETAS.index(x) for x in a[1:]]
        ts["cores"] = cores
    return ts


# ---------------------------------------------------------------- mapas
_marcos = re.findall(r"^\s*const LANDMARK_(\w+)", F.ler("constants/landmark_constants.asm"), re.M)
_rotulos = [a[2] for a in F.macro("data/maps/landmarks.asm", "landmark")]
_textos = {r: re.sub(r"<BSP>", " ", t) for r, t in re.findall(r'^(\w+Name):\s*db "([^"@]*)@"', F.ler("data/maps/landmarks.asm"), re.M)}
NOME_MARCO = {c: J.LUGAR.get(c) or titulo(_textos[r].strip()) for c, r in zip([c for c in _marcos if c not in ("GIFT", "EVENT")], _rotulos, strict=True) if c != "SPECIAL"}
NOMES_ESPECIES = {}


def nome_secao(mid):
    return J.SECAO.get(mid) or NOME_MARCO[_m[mid]["marco"].removeprefix("LANDMARK_")]


def _curto(mid, nome, secao):
    if mid in J.CURTO:
        return J.CURTO[mid]
    s = nome.replace("_", " ").replace("Pokecenter", "PokémonCenter").replace("Pokemon", "Pokémon").replace("DeptStore", "DeptStore")
    s = re.sub(r"(?<=[a-zé])(?=[A-Z0-9])|(?<=[0-9][RF])(?=[A-Z])|(?<=[0-9])(?=[A-Z][a-z])", " ", s)
    a, b = s.split(), re.sub(r"[.']", "", secao).split()
    while a and b and a[0].lower() == b[0].lower():
        a, b = a[1:], b[1:]
    s = " ".join(a)
    for de, para in J.TROCA_NOME:
        s = re.sub(de, para, s)
    return s


mapas, layouts, secoes = {}, {}, {}
for _id, _d in _m.items():
    _o = f"maps/{_d['nome']}.asm"
    _s = nome_secao(_id)
    secoes[_s] = _s
    _cs = re.findall(r"^\s*const (\w+)", F.ler(_o).split("_MapScripts:")[0], re.M)
    _objs = []
    for _n, _a in enumerate(F.macro(_o, "object_event")):
        _objs.append({"x": num(_a[0]), "y": num(_a[1]), "sprite": _a[2], "mov": _a[3], "horas": (_a[6], _a[7]), "tipo": _a[9], "script": _a[11], "evento": _a[12], "const": _cs[_n] if _n < len(_cs) else None})
    _w, _h = _d["tamanho"]
    mapas["MAP_" + _id] = {
        "id": "MAP_" + _id, "name": _d["nome"], "curto": _curto(_id, _d["nome"], _s), "region_map_section": _s, "layout": "MAP_" + _id, "tileset": _d["tileset"],
        "connections": [{"direction": {"north": "up", "south": "down", "west": "left", "east": "right"}[a], "map": "MAP_" + b, "offset": n * 2} for a, b, n in _d["ligacoes"]],
        "_warps": [(num(a[0]), num(a[1]), a[2], int(a[3])) for a in F.macro(_o, "warp_event")], "objetos": _objs,
        "placas": [{"x": num(a[0]), "y": num(a[1]), "tipo": a[2], "script": a[3]} for a in F.macro(_o, "bg_event")],
        "requires_flash": _d["luz"] == "PALETTE_DARK", "ambiente": _d["ambiente"], "grupo": _d["grupo"], "pesca": _d["pesca"],
    }
    layouts["MAP_" + _id] = {"width": _w * 2, "height": _h * 2}
usados = [f"MAP_{m}" for m in ORDEM]


def script(mid):
    return F.ler(f"maps/{mapas[mid]['name']}.asm")


def _trocas(mid):
    """{(bx, by): [(bloco, comentário)]} dos blocos que um script troca."""
    saida = defaultdict(list)
    texto = (F.pasta / f"maps/{mapas[mid]['name']}.asm").read_text(encoding="utf8")
    for x, y, b, c in re.findall(r"^\s*changeblock\s+(\d+),\s*(\d+),\s*(\$\w+)\s*;?\s*(.*)$", texto, re.M):
        if (num(b), c) not in saida[int(x) // 2, int(y) // 2]:
            saida[int(x) // 2, int(y) // 2].append((num(b), c))
    for a in re.findall(r"^\s*ugdoor_def\s+([^;\n]+)", texto, re.M):
        p = [num(x) for x in a.split(",") if x.strip()]
        for i in range(0, len(p), 4):
            saida[p[i] // 2, p[i + 1] // 2] += [(p[i + 3], "open")]
    return saida


def blocos(mid):
    """Blocos do mapa com as portas abertas, escadas e buracos que os scripts fazem aparecer."""
    w, h = layouts[mid]["width"] // 2, layouts[mid]["height"] // 2
    b = list((F.pasta / BLK[mapas[mid]["name"]]).read_bytes())
    b = (b + [b[-1]] * (w * h))[: w * h]
    for (x, y), l in _trocas(mid).items():
        for regra in (r"^(open|unlocked|stairs|ladder|left hole|right hole|hole)", r"^(fallen|floor)"):
            novos = [n for n, c in l if re.search(regra, c)]
            if novos:
                b[y * w + x] = novos[-1]
                break
    return w, h, b


PAREDES = [{(1, 0)}, {(-1, 0)}, {(0, -1)}, {(0, 1)}, {(0, 1), (1, 0)}, {(0, 1), (-1, 0)}, {(0, -1), (1, 0)}, {(0, -1), (-1, 0)}]  # na ordem de COLL_RIGHT_WALL
PULOS = [{(1, 0)}, {(-1, 0)}, {(0, -1)}, {(0, 1)}, {(1, 0), (0, 1)}, {(0, 1), (-1, 0)}, {(0, -1), (1, 0)}, {(0, -1), (-1, 0)}]


class Mapa:
    da_para_pescar = da_para_pescar

    def __init__(self, mid):
        m = self.m = mapas[mid]
        ts = tileset(m["tileset"])
        lw, lh, bl = blocos(mid)
        self.w, self.h = lw * 2, lh * 2
        n = self.w * self.h
        self.col = [ts["colisao"][bl[i // self.w // 2 * lw + i % self.w // 2] * 4 + i // self.w % 2 * 2 + i % 2] for i in range(n)]
        self.livre = [CHAO[c] == "LAND" for c in self.col]
        self.agua = [CHAO[c] == "WATER" for c in self.col]
        self.balcao = {i for i, c in enumerate(self.col) if c in (0x90, 0x98)}
        self.obst, self.warps, self.leva = defaultdict(list), {}, {}
        for i, c in enumerate(self.col):
            if c in (0x12, 0x1A):
                self.livre[i] = True
                self.obst[i].append("Cut")
            elif c in (0x24, 0x2C):
                self.obst[i].append("Whirlpool")
        for o in m["objetos"]:
            if o["mov"] in J.OBSTACULO:
                self.obst[o["y"] * self.w + o["x"]].append(J.OBSTACULO[o["mov"]])
        for passa, hab in J.BARREIRAS.get(mid[4:], []):
            for i in range(n):
                if passa(i % self.w, i // self.w):
                    self.obst[i].append(hab)
        for x, y, d, k in m["_warps"]:
            c = self.col[y * self.w + x]
            if "MAP_" + d in mapas and (c & 0xF0 == 0x70 or c in (0x60, 0x68)) and k > 0:
                ds = mapas["MAP_" + d]["_warps"]
                self.warps[y * self.w + x] = ("MAP_" + d, ds[k - 1][0], ds[k - 1][1])

    def sai(self, i, d):
        if self.col[i] in DESCE_SOZINHO and i in self.warps:
            return d == (0, 1)
        return not (self.col[i] & 0xF0 in (0xB0, 0xC0) and d in PAREDES[self.col[i] & 7])

    def pula(self, i, d):
        if self.col[i] & 0xF0 != 0xA0 or d not in PULOS[self.col[i] & 7]:
            return False
        x, y = i % self.w + d[0], i // self.w + d[1]
        return 0 <= x < self.w and 0 <= y < self.h and not self.livre[y * self.w + x]

    def entra(self, i, j, d, agua):
        c = self.col[j]
        if c & 0xF0 in (0xB0, 0xC0) and (-d[0], -d[1]) in PAREDES[c & 7]:
            return False
        return "Waterfall" if c == 0x33 and d == (0, -1) else True


_mapas = {}
DESCE_SOZINHO = {0x71, 0x73, 0x75, 0x79, 0x7a, 0x7b, 0x7d}  # quem chega por porta, escada ou caverna já sai andando para baixo


def mapa(mid):
    if mid not in _mapas:
        _mapas[mid] = Mapa(mid)
    return _mapas[mid]


for _mid in usados:  # só valem as passagens que o chão aciona
    _g, _x = mapa(_mid), []
    for _n, (_a, _b, _c, _k) in enumerate(mapas[_mid]["_warps"], 1):
        if _b * _g.w + _a in _g.warps:
            _x.append({"x": _a, "y": _b, "dest_map": "MAP_" + _c, "n": _k})
    mapas[_mid]["warp_events"] = _x

script_warp = defaultdict(set)
for _mid in usados:
    for _, _n, _m2 in F.macro(f"maps/{mapas[_mid]['name']}.asm", "elevfloor"):
        _x, _y, *_ = mapas["MAP_" + _m2]["_warps"][int(_n) - 1]
        script_warp[_mid].add(("MAP_" + _m2, _x, _y))
for _a, _b, _x, _y, *_h in J.VIAGENS:
    if f"MAP_{_b}" in mapas and f"MAP_{_a}" in mapas:
        script_warp["MAP_" + _a].add(("MAP_" + _b, _x, _y, *_h))

EXTERNOS = [m for m in usados if mapas[m]["ambiente"] in ("TOWN", "ROUTE")]


def itens_do_chao(mid):
    """[(x, y, item, constante do objeto)] das bolas de item."""
    t = F.rotulos(f"maps/{mapas[mid]['name']}.asm")
    return [(o["x"], o["y"], re.search(r"itemball (\w+)", t[o["script"]])[1], o["const"]) for o in mapas[mid]["objetos"] if o["tipo"] == "OBJECTTYPE_ITEMBALL"]


def itens_escondidos(mid):
    t = F.rotulos(f"maps/{mapas[mid]['name']}.asm")
    return [(p["x"], p["y"], re.search(r"hiddenitem (\w+)", t[p["script"]])[1]) for p in mapas[mid]["placas"] if p["tipo"] == "BGEVENT_ITEM"]


_frutas = re.findall(r"^\s*db (\w+)", F.ler("data/items/fruit_trees.asm"), re.M)
_ordem_frutas = [c for c in re.findall(r"^\s*const (FRUITTREE_\w+)", F.ler("constants/script_constants.asm"), re.M)]


def arvores(mid):
    """[(x, y, fruta, constante)] das árvores de frutas."""
    t, saida = F.rotulos(f"maps/{mapas[mid]['name']}.asm"), []
    for o in mapas[mid]["objetos"]:
        if m := re.match(r"\s*fruittree (\w+)", t.get(o["script"], "")):
            saida.append((o["x"], o["y"], _frutas[_ordem_frutas.index(m[1])], m[1]))
    return saida


def pontos(mid):
    """Casas com itens, para o teste de alcance."""
    return [("item", x, y, i) for x, y, i, _ in itens_do_chao(mid)] + [("escondido", *x) for x in itens_escondidos(mid)] + [("fruta", x, y, i) for x, y, i, _ in arvores(mid)]


# ---------------------------------------------------------------- desenho
def _pal(rel):
    """Grupos de 4 cores, na ordem do arquivo."""
    v = [int(x) for l in re.findall(r"RGB ([\d, ]+)", F.ler(rel)) for x in l.replace(" ", "").split(",") if x]
    cores = [tuple(v[i:i + 3]) for i in range(0, len(v), 3)]
    return [cores[i:i + 4] for i in range(0, len(cores), 4)]


CENARIO = _pal("gfx/tilesets/bg_tiles.pal")
TELHADO = _pal("gfx/tilesets/roofs.pal")  # por grupo de mapas: duas cores de dia, duas de noite
_telhas = [m for m in re.findall(r"^\s*db (-1|ROOF_\w+)", F.ler("data/maps/roofs.asm"), re.M)]
_pngs = re.findall(r'INCBIN "gfx/tilesets/roofs/(\w+)\.2bpp"', F.ler("data/maps/roofs.asm"))
_ordem_telhas = re.findall(r"^\s*const (ROOF_\w+)", F.ler("data/maps/roofs.asm") + F.ler("constants/tileset_constants.asm"), re.M)
PROPRIAS = {"TILESET_POKECOM_CENTER": "pokecom_center", "TILESET_BATTLE_TOWER_INSIDE": "battle_tower_inside", "TILESET_ICE_PATH": "ice_path", "TILESET_HOUSE": "house", "TILESET_RADIO_TOWER": "radio_tower"}


def cores_do_mapa(mid):
    """As 8 paletas do mapa de dia, como o jogo monta (LoadMapPals)."""
    m = mapas[mid]
    if J.VERSAO == "Crystal":  # alguns cenários têm paleta própria
        if m["tileset"] == "TILESET_MANSION":
            p = _pal("gfx/tilesets/mansion_1.pal")
            return [*p[:3], p[6], _pal("gfx/tilesets/mansion_2.pal")[0], p[5], p[8], p[7]]
        if m["tileset"] in PROPRIAS and not (m["tileset"] == "TILESET_ICE_PATH" and m["ambiente"] == "INDOOR"):
            return _pal(f"gfx/tilesets/{PROPRIAS[m['tileset']]}.pal")
    if m["ambiente"] in ("INDOOR", "GATE"):
        return [*CENARIO[0x20:0x27], CENARIO[7]]
    p = [list(x) for x in CENARIO[8:16]]
    if m["ambiente"] in ("TOWN", "ROUTE"):
        p[3] = CENARIO[0x28]
        p[6][1:3] = TELHADO[m["grupo"]][:2]
    return p


_ladrilhos = {}


def tons(caminho):
    """PNG cinza do jogo -> imagem indexada: 0 é o tom mais claro."""
    return Image.open(caminho).convert("L").point([3 - (v + 42) // 85 for v in range(256)])


def _cortar(caminho):
    im = tons(caminho)
    return [im.crop((x, y, x + 8, y + 8)) for y in range(0, im.height, 8) for x in range(0, im.width, 8)]


def desenhar(mid):
    m = mapas[mid]
    ts = tileset(m["tileset"])
    lw, lh, bl = blocos(mid)
    if m["tileset"] not in _ladrilhos:
        _ladrilhos[m["tileset"]] = _cortar(ts["png"])
    tiles, prontos, saida = list(_ladrilhos[m["tileset"]]), {}, Image.new("P", (lw * 32, lh * 32))
    telha = _telhas[m["grupo"]]
    if m["tileset"] in ("TILESET_JOHTO", "TILESET_JOHTO_MODERN", "TILESET_BATTLE_TOWER_OUTSIDE") and telha != "-1":
        tiles[10:19] = _cortar(F.pasta / f"gfx/tilesets/roofs/{_pngs[_ordem_telhas.index(telha)]}.png")
    for i, b in enumerate(bl):
        if b not in prontos:
            prontos[b] = q = Image.new("L", (32, 32))
            for k, t in enumerate(ts["blocos"][b * 16:b * 16 + 16]):
                banco, n = ("1", t - 0x80 + 96) if t >= 0x80 else ("0", t)
                if n < len(tiles):
                    cor = ts["cores"][banco][t & 0x7F]
                    q.paste(tiles[n].point([v + cor * 4 for v in range(256)]) if cor else tiles[n], (k % 4 * 8, k // 4 * 8))
        saida.paste(prontos[b], (i % lw * 32, i // lw * 32))
    saida.putpalette([c for p in cores_do_mapa(mid) for cor in p for c in tela_cgb(*cor)])
    return saida
