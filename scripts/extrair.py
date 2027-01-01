"""Gera dados/<jogo> a partir da decompilação. Pode ser rodado de novo a qualquer momento.

Uso: python extrair.py emerald | firered | leafgreen | ruby | sapphire
"""
import importlib
import json
import re
import shutil
import sys
import struct
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from math import isqrt

from PIL import Image

from cenas import POR_FORA, Caminhos, fase_mapa, montar, nome_curto, nome_mapa, passagens, tamanho
from traduzir import traduzir
from comum import BASE, DADOS, JOGO, J, blocos, campo, gravar, ler, ler_json, strings_c, textos, titulo
from mundo import layouts, mapas, pasta_tileset, usados
from presentes import donos

R = importlib.import_module(J.__name__.replace("jogo_", "regras_"))
SAIDA = DADOS / JOGO
IMG = DADOS / J.IMAGENS / "img"

_tilesets = {}


SO_DADOS = "--so-dados" in sys.argv  # reaproveita os mapas já desenhados


def paleta(caminho):
    return [tuple(map(int, l.split())) for l in caminho.read_text().splitlines()[3:19]]


def tileset(nome, tipo):
    if nome not in _tilesets:
        d = BASE / "data/tilesets" / tipo / pasta_tileset(nome)
        g = d.parent / J.DESENHO_EMPRESTADO.get(d.name, d.name)
        im = Image.open(g / "tiles.png")
        px = im.load()
        tiles = [[[px[x + i, y + j] & 15 for i in range(8)] for j in range(8)]
                 for y in range(0, im.height, 8) for x in range(0, im.width, 8)]
        bruto = (d / "metatiles.bin").read_bytes()
        _tilesets[nome] = (tiles, struct.unpack(f"<{len(bruto) // 2}H", bruto),
                           [paleta(g / f"palettes/{i:02}.pal") for i in range(16)])
    return _tilesets[nome]


def blocos_do_mapa(l):
    n = l["width"] * l["height"]
    return struct.unpack(f"<{n}H", (BASE / l["blockdata_filepath"]).read_bytes()[: n * 2])


def desenhar(l):
    prim, sec = tileset(l["primary_tileset"], "primary"), tileset(l["secondary_tileset"], "secondary")
    im, cache = Image.new("RGB", (l["width"] * 16, l["height"] * 16)), {}
    for i, b in enumerate(blocos_do_mapa(l)):
        mt = b & 0x3FF
        if mt not in cache:
            q = Image.new("RGB", (16, 16), prim[2][0][0])
            qp = q.load()
            origem, base = (prim[1], mt) if mt < J.PRIMARIOS else (sec[1], mt - J.PRIMARIOS)
            for k in range(8):
                e = origem[base * 8 + k]
                t, pal = e & 0x3FF, e >> 12
                conj, ti = (prim[0], t) if t < J.PRIMARIOS else (sec[0], t - J.PRIMARIOS)
                if ti >= len(conj):
                    continue
                cores = (prim if pal < J.PALETAS else sec)[2][pal]
                for y in range(8):
                    for x in range(8):
                        c = conj[ti][7 - y if e & 0x800 else y][7 - x if e & 0x400 else x]
                        if c:
                            qp[(k % 2) * 8 + x, (k % 4 // 2) * 8 + y] = cores[c]
            cache[mt] = q
        im.paste(cache[mt], (i % l["width"] * 16, i // l["width"] * 16))
    return im


# ---------------------------------------------------------------- itens
itens, codigo_item = R.itens()  # os TMs têm dois nomes no código
icone_de = dict(re.findall(r"\[(ITEM_\w+)\]\s*=\s*\{gItemIcon_(\w+),", ler("src/data/item_icon_table.h")))
paleta_de = dict(re.findall(r"\[(ITEM_\w+)\]\s*=\s*\{gItemIcon_\w+, gItemIconPalette_(\w+)\}", ler("src/data/item_icon_table.h")))
caminho_icone = dict(re.findall(r'gItemIcon_(\w+)\[\]\s*=\s*INC\w+\("(graphics/items/icons/\w+)\.', ler("src/data/graphics/items.h")))
caminho_pal = dict(re.findall(r'gItemIconPalette_(\w+)\[\]\s*=\s*INC\w+\("(graphics/items/[\w/]+)\.', ler("src/data/graphics/items.h")))
item_do_script = dict(re.findall(r"(\w+)::\s*\n\s*finditem (ITEM_\w+)", ler("data/scripts/item_ball_scripts.inc")))


def colorir(origem, cores, destino, quadro=None):
    """Aplica uma paleta .pal a um PNG indexado, com a cor 0 transparente."""
    im = Image.open(origem)
    if quadro:
        im = im.crop(quadro)
    px = im.load()
    saida = Image.new("RGBA", im.size)
    sp = saida.load()
    for y in range(im.height):
        for x in range(im.width):
            c = px[x, y] & 15
            if c:
                sp[x, y] = (*cores[c], 255)
    destino.parent.mkdir(parents=True, exist_ok=True)
    saida.save(destino, optimize=True)


def salvar_icone(iid):
    cod = iid if iid in icone_de else codigo_item[iid]
    arq = BASE / (caminho_icone[icone_de[cod]] + ".png")
    pal = BASE / (caminho_pal[paleta_de[cod]] + ".pal")
    if pal.exists():
        cores = paleta(pal)
    else:
        p = Image.open(arq).getpalette()
        cores = [tuple(p[i:i + 3]) for i in range(0, 48, 3)]
    colorir(arq, cores, IMG / "itens" / f"{iid[5:].lower()}.png")


SORTEIO = {"nome": "Item sorteado", "descricao": "O jogo sorteia o que você ganha.", "img": "sorteio", "onde": []}
FORMAS = {"setwildbattle": "Batalha única", "seteventmon": "Batalha única", "givemon": "Presente", "giveegg": "Ovo", "trade": "Troca com NPC"}


def marcadores(caminhos):
    """{mapa: [marcador]} com tudo que dá para pegar, receber ou enfrentar uma vez."""
    saida = defaultdict(list)

    def por(mid, ident, tipo, x, y, **resto):
        assert len(ident) <= 80 and all(k["id"] != ident for k in saida[mid]), ident
        achado = caminhos.ate(mid, x, y)
        achado["precisa"] = [*dict.fromkeys([*J.EXIGE_MARCADOR.get(ident, []), *achado["precisa"]])]
        saida[mid].append({"id": ident, "tipo": tipo, "x": x, "y": y, **resto, **achado})

    def tipo_item(iid, padrao):
        return "tm" if re.match(r"ITEM_[TH]M_?", iid) else padrao

    for mid in usados:
        m = mapas[mid]
        for o in m["object_events"]:
            if o["script"] in item_do_script:
                iid = item_do_script[o["script"]]
                por(mid, o["flag"], tipo_item(iid, "item"), o["x"], o["y"], item=iid)
            elif "BERRY_TREE" in o["graphics_id"]:
                arv = o["trainer_sight_or_berry_tree_id"]
                if arv in R.berry_da_arvore:  # canteiros vazios existem só para o jogador plantar
                    por(mid, arv, "berry", o["x"], o["y"], item=R.berry_da_arvore[arv])
        for b in m["bg_events"]:
            if b["type"] == "hidden_item" and b["item"] != "ITEM_NONE":  # ITEM_NONE são fichas do Game Corner
                por(mid, b["flag"], "escondido", b["x"], b["y"], item=b["item"])
    vistos = set()
    for (mid, alvo), l in donos().items():
        curto = mid.removeprefix("MAP_")
        alvo = R.filtrar(mid, curto, alvo)
        if alvo is None or (mid, alvo) in vistos:
            continue
        l.sort(key=lambda d: (d["ordem"], d["x"], d["y"]))
        grupos = []  # o mesmo script em dois donos é uma entrega só, menos Kecleon, que são vários
        for d in l:
            g = next((g for g in grupos if (g["x"], g["y"]) == (d["x"], d["y"]) or (g["rotulo"] == d["rotulo"] and alvo != "SPECIES_KECLEON")), None)
            if g is None:
                grupos.append(d)
        if (mid, alvo) in R.UM_SO or mid in R.UM_SO:
            grupos = grupos[:1]
        for n, d in enumerate(grupos, 1):
            ident = f"NPC_{curto}_{alvo.split('_', 1)[-1]}" + (f"_{n}" if n > 1 else "")
            if alvo.startswith("SPECIES_"):
                nivel = int(d["valor"]) if d["valor"] and d["valor"].isdigit() else 5 if d["cmd"] == "giveegg" else None
                por(mid, ident, "fixo", d["x"], d["y"], especie=alvo, forma="Inicial" if mid in J.INICIAIS else FORMAS[d["cmd"]], nivel=nivel)
            else:
                chao = d["ordem"] == 1 and "BLENDER" not in d["rotulo"].upper() or "FOSSIL" in d["gfx"]
                por(mid, ident, tipo_item(alvo, "item" if chao else "npc"), d["x"], d["y"], item=alvo)
            vistos.add((mid, alvo))
    for mid, dono, alvo in J.CENAS:
        assert (mid, alvo) not in vistos, alvo
        objs = mapas[mid]["object_events"]
        o = next(o for o in objs if o.get("local_id") == dono)
        ident = f"NPC_{mid.removeprefix('MAP_')}_{alvo.split('_', 1)[-1]}"
        if alvo.startswith("SPECIES_"):
            por(mid, ident, "fixo", o["x"], o["y"], especie=alvo, forma="Batalha única", nivel=40)
        else:
            por(mid, ident, tipo_item(alvo, "npc"), o["x"], o["y"], item=alvo)
    R.iniciais(por)
    return saida


def lojas():
    """{item: [mapa]} do que é vendido por dinheiro ou trocado por pontos."""
    saida = defaultdict(list)
    for mid in usados:
        t = scripts_mapa.get(mapas[mid]["name"], "")
        for rot in re.findall(r"pokemart (\w+)", t):
            corpo = re.search(rf"^{rot}::?\n(.*?)(?:pokemartlistend|\n\w|\Z)", t, re.M | re.S)
            for i in re.findall(r"\.2byte (ITEM_\w+)", corpo.group(1)) if corpo else []:
                if i != "ITEM_NONE" and (mid, "") not in saida[i]:
                    saida[i].append((mid, ""))
        for i, como in R.vendas(mid, t, itens):
            if i in itens and (mid, como) not in saida[i]:
                saida[i].append((mid, como))
    return saida


# ---------------------------------------------------------------- encontros
def grupo_encontros(base, filtro=lambda r: True):
    g = next(g for g in ler_json("src/data/wild_encounters.json", base)["wild_encounter_groups"] if g["label"] == "gWildMonHeaders")
    return g, [e for e in g["encounters"] if filtro(e["base_label"])]


campos_enc, encontros = grupo_encontros(None, R.tabela_vale)
TAXAS = {f["type"]: f["encounter_rates"] for f in campos_enc["fields"]}
VARAS = next(f["groups"] for f in campos_enc["fields"] if f["type"] == "fishing_mons")
encontros = [e for e in encontros if e["map"] in usados]


def metodo_terra(mid):
    return "Grama" if mapas[mid]["map_type"] in ("MAP_TYPE_ROUTE", "MAP_TYPE_CITY", "MAP_TYPE_TOWN", "MAP_TYPE_OCEAN_ROUTE") else "Andando"


FREQ_MAXIMA = int(re.search(r"#define MAX_ENCOUNTER_RATE (\d+)", ler("src/wild_encounter.c")).group(1))


def das_pedras(taxa):
    """De cada 100 pedras quebradas, quantas têm Pokémon: a conta do jogo é taxa * 16 em FREQ_MAXIMA."""
    c = round(taxa * 1600 / FREQ_MAXIMA, 1)
    return int(c) if c == int(c) else c


def facilidade(l):
    """Chance de verdade na hora de escolher o melhor lugar: a maioria das pedras não tem nada."""
    return (l["chance"] or 0) * l.get("pedras", 100) / 100


def tabela(e):
    """Um registro por (método, espécie), somando as vagas repetidas."""
    linhas = {}
    for tipo, taxas in TAXAS.items():
        if tipo not in e or tipo == "land_mons" and e["map"] in getattr(J, "SEM_GRAMA", ()):
            continue
        for i, mon in enumerate(e[tipo]["mons"]):
            if tipo == "land_mons":
                met = metodo_terra(e["map"])
            elif tipo == "fishing_mons":
                met = {"old_rod": "Old Rod", "good_rod": "Good Rod", "super_rod": "Super Rod"}[next(k for k, v in VARAS.items() if i in v)]
            else:
                met = "Rock Smash" if tipo == "rock_smash_mons" else "Mergulho, nas algas" if "UNDERWATER" in e["map"] else "Surf"
            r = linhas.setdefault((met, mon["species"]), {"metodo": met, "especie": mon["species"], "chance": 0, "min": 100, "max": 0})
            r["chance"] += taxas[i]
            if tipo == "rock_smash_mons":
                r["pedras"] = das_pedras(e[tipo]["encounter_rate"])
            r["min"], r["max"] = min(r["min"], mon["min_level"]), max(r["max"], mon["max_level"])
    return list(linhas.values())


por_especie, por_mapa = defaultdict(list), {}
for e in encontros:
    t = tabela(e)
    por_mapa[e["map"]] = t
    for r in t:
        por_especie[r["especie"]].append({"mapa": e["map"], "local": nome_mapa(e["map"]), "posGame": fase_mapa(e["map"]) == "posgame",
                                          **{k: r[k] for k in ("metodo", "chance", "min", "max", "pedras") if k in r}})
R.encontros_extras(por_especie, por_mapa, nome_mapa)

# trocas dentro do jogo
scripts_mapa = {p.parent.name: ler(p.relative_to(BASE)) for p in (BASE / "data/maps").glob("*/scripts.inc")}
trocas = {}
for chave, corpo in re.findall(r"\[(INGAME_TRADE_\w+)\]\s*=\s*\{(.*?)\n    \}", ler(J.TROCAS), re.S):
    mid = next(m["id"] for m in mapas.values() if chave in scripts_mapa.get(m["name"], ""))
    trocas[campo(corpo, "species")] = {"local": nome_mapa(mid), "mapa": mid, "pede": re.search(r"requestedSpecies = (\w+)", corpo).group(1)}

# ---------------------------------------------------------------- espécies
nomes = {k: titulo(v) for k, v in textos("src/data/text/species_names.h").items()}
info = blocos("src/data/pokemon/species_info.h", "SPECIES_")
dex_h = ler("include/constants/pokedex.h")
nacional = {n: i for i, n in enumerate(["NONE"] + [x for x in re.findall(r"NATIONAL_DEX_(\w+),", dex_h.split("NATIONAL_DEX_NONE,")[1].split("}")[0])])}
regional = R.regional(dex_h, nacional)  # {nome: número na Pokédex da região}
evolucoes = {}
for sp, corpo in re.findall(r"\[(SPECIES_\w+)\]\s*=\s*\{((?:\{[^{}]*\},?\s*)+)\}", ler("src/data/pokemon/evolution.h")):
    evolucoes[sp] = re.findall(r"\{(EVO_\w+),\s*(\w+),\s*(SPECIES_\w+)\}", corpo)
anterior = {c: a for a, l in evolucoes.items() for _, _, c in l}

hab_nomes = {k: titulo(v) for k, v in re.findall(r'\[(ABILITY_\w+)\]\s*=\s*_\("([^"]*)"\)', ler("src/data/text/abilities.h"))}
hab_txt = strings_c("src/data/text/abilities.h") | dict(re.findall(r'(s\w+Description)\[\]\s*=\s*_\("([^"]*)"\)', ler("src/data/text/abilities.h")))
hab_desc = {k: hab_txt.get(v, "") for k, v in re.findall(r"\[(ABILITY_\w+)\]\s*=\s*(s\w+)", ler("src/data/text/abilities.h"))}

ORDEM_TIPOS = re.findall(r"#define TYPE_(\w+)\s+(\d+)", ler("include/constants/pokemon.h"))
FISICOS = {t for t, n in ORDEM_TIPOS if int(n) < 9}
TIPOS = [t for t, n in ORDEM_TIPOS if t not in ("NONE", "MYSTERY")]
efic = {}
for a, d, m in re.findall(r"TYPE_(\w+),\s*TYPE_(\w+),\s*TYPE_MUL_(\w+)", ler("src/battle_main.c").split("gTypeEffectiveness[336]")[1].split("};")[0]):
    efic[a, d] = {"NOT_EFFECTIVE": 0.5, "SUPER_EFFECTIVE": 2, "NO_EFFECT": 0}[m]

mov_nomes = {k: titulo(v) for k, v in textos("src/data/text/move_names.h").items()}
maquina = R.maquinas()  # {golpe sem prefixo: "TM01"}
for iid, mv in R.golpe_do_item(itens).items():
    itens[iid]["nome"] += " " + mov_nomes[mv]
mov_txt = strings_c(R.DESC_GOLPES)
mov_desc = {k: mov_txt.get(v, "") for k, v in re.findall(r"\[(MOVE_\w+)\s*- 1\]\s*=\s*([sg]\w+)", ler(R.DESC_GOLPES))}
golpes = {}
for mv, c in blocos("src/data/battle_moves.h", "MOVE_").items():
    tipo, poder = campo(c, "type")[5:], int(campo(c, "power"))
    golpes[mv] = {"nome": mov_nomes[mv], "tipo": tipo, "poder": poder, "precisao": int(campo(c, "accuracy")), "pp": int(campo(c, "pp")),
                  "categoria": "Status" if poder == 0 else "Físico" if tipo in FISICOS else "Especial", "descricao": mov_desc.get(mv, "")}

lvl_corpo = {n: [[int(a), b] for a, b in re.findall(r"LEVEL_UP_MOVE\(\s*(\d+),\s*(MOVE_\w+)\)", c)]
             for n, c in re.findall(r"(s\w+LevelUpLearnset)\[\]\s*=\s*\{(.*?)\};", ler("src/data/pokemon/level_up_learnsets.h"), re.S)}
por_nivel = {s: lvl_corpo[n] for s, n in re.findall(r"\[(SPECIES_\w+)\]\s*=\s*(s\w+)", ler("src/data/pokemon/level_up_learnset_pointers.h"))}
tmhm = R.tmhm()
tutor = {}
for parte in ler("src/data/pokemon/tutor_learnsets.h").split("[SPECIES_")[1:]:
    tutor["SPECIES_" + re.match(r"\w+", parte).group(0)] = re.findall(r"TUTOR\((MOVE_\w+)\)", parte)
R.tutor_extra(tutor)
ovo = {f"SPECIES_{s}": re.findall(r"MOVE_\w+", c) for s, c in re.findall(r"egg_moves\((\w+),(.*?)\)", ler("src/data/pokemon/egg_moves.h"), re.S)}

# exclusividade: em que versões a família aparece, e onde, nas outras
versoes, em_outras = R.versoes(grupo_encontros, encontros)


def raiz(sp):
    while sp in anterior:
        sp = anterior[sp]
    return sp


def familia(sp):
    saida, fila = [], [raiz(sp)]
    while fila:
        s = fila.pop(0)
        saida.append(s)
        fila += [c for _, _, c in evolucoes.get(s, [])]
    return saida


def texto_evolucao(tipo, valor, para):
    n = valor
    item = itens[valor]["nome"] if valor.startswith("ITEM_") else ""
    return {
        "EVO_LEVEL": f"Nível {n}", "EVO_ITEM": f"Usar {item}", "EVO_TRADE": "Troca", "EVO_TRADE_ITEM": f"Troca segurando {item}",
        "EVO_FRIENDSHIP": "Subir de nível com amizade 220+", "EVO_FRIENDSHIP_DAY": "Subir de nível de dia, amizade 220+",
        "EVO_FRIENDSHIP_NIGHT": "Subir de nível de noite, amizade 220+",
        "EVO_LEVEL_SILCOON": f"Nível {n}, definido ao acaso (50%)", "EVO_LEVEL_CASCOON": f"Nível {n}, definido ao acaso (50%)",
        "EVO_LEVEL_ATK_GT_DEF": f"Nível {n}, Attack maior que Defense", "EVO_LEVEL_ATK_LT_DEF": f"Nível {n}, Attack menor que Defense",
        "EVO_LEVEL_ATK_EQ_DEF": f"Nível {n}, Attack igual a Defense", "EVO_LEVEL_NINJASK": f"Nível {n}",
        "EVO_LEVEL_SHEDINJA": f"Nível {n}, com vaga na equipe", "EVO_BEAUTY": f"Subir de nível com Beauty {n}+",
    }[tipo] + R.nota_evolucao(tipo, nacional[para[8:]])


def chance_captura(taxa, bola, hp1=False):
    """Mesma conta do jogo (Cmd_handleballthrow), sem status. HP cheio, ou 1 de 20 de HP."""
    odds = (taxa * bola // 10) * (58 if hp1 else 20) // 60
    if odds > 254:
        return 100.0
    if odds == 0:
        return 0.0
    passo = 1048560 // isqrt(isqrt(16711680 // odds))
    return round(min(1, passo / 65536) ** 4 * 100, 1)


def golpes_no_nivel(sp, nivel):
    """Os 4 últimos golpes aprendidos, como o jogo monta um Pokémon selvagem."""
    atuais = []
    for n, m in por_nivel[sp]:
        if n <= nivel and m not in atuais:
            atuais = (atuais + [m])[-4:]
    return atuais


PERIGOS = {"MOVE_TELEPORT": "fugir com Teleport", "MOVE_ROAR": "encerrar a batalha com Roar", "MOVE_WHIRLWIND": "encerrar a batalha com Whirlwind",
           "MOVE_SELF_DESTRUCT": "desmaiar usando Self-Destruct", "MOVE_EXPLOSION": "desmaiar usando Explosion", "MOVE_MEMENTO": "desmaiar usando Memento"}


def dicas(sp, taxa, tipos, locais, batalhas):
    bolas = {"Poké Ball": 10, "Great Ball": 15, "Ultra Ball": 20}
    if {"WATER", "BUG"} & set(tipos):
        bolas["Net Ball"] = 30
    chances = [{"bola": b, "cheio": chance_captura(taxa, m), "um": chance_captura(taxa, m, True)} for b, m in bolas.items()]
    rec = next((c["bola"] for c in chances[:3] if c["um"] >= 50), "Ultra Ball")
    cuidados = {}
    for a, b in [(l["min"], l["max"]) for l in locais] + [(b["nivel"], b["nivel"]) for b in batalhas]:
        for n in range(a, b + 1):
            for m in golpes_no_nivel(sp, n):
                if m in PERIGOS:
                    cuidados[m] = min(n, cuidados.get(m, 100))
    return {"taxa": taxa, "chances": chances, "recomendada": rec, "selvagem": bool(locais or batalhas),
            "cuidados": [f"A partir do nível {n}, pode {PERIGOS[m]}." for m, n in cuidados.items()]}


def especie(sp):
    c, n = info[sp], sp[8:]
    st = {k: int(campo(c, "base" + k)) for k in ("HP", "Attack", "Defense", "SpAttack", "SpDefense", "Speed")}
    if sp == "SPECIES_DEOXYS":  # cada versão tem uma forma, com stats próprios
        st = {k: int(re.search(rf"\[STAT_{e}\]\s*=\s*(\d+)", R.DEOXYS).group(1)) for k, e in zip(st, ("HP", "ATK", "DEF", "SPATK", "SPDEF", "SPEED"))}
    tipos = list(dict.fromkeys(t[5:] for t in re.findall(r"TYPE_\w+", campo(c, "types") or re.search(r"\.types = (.*)", c).group(1))))
    habs = [h for h in dict.fromkeys(re.findall(r"ABILITY_\w+", re.search(r"\.abilities = (.*)", c).group(1))) if h != "ABILITY_NONE"]
    comum_, raro = campo(c, "itemCommon"), campo(c, "itemRare")
    itens_selv = []
    if comum_ == raro != "ITEM_NONE":
        itens_selv = [{"item": comum_, "chance": 100}]
    else:
        itens_selv = [{"item": i, "chance": p} for i, p in ((comum_, 50), (raro, 5)) if i != "ITEM_NONE"]
    locais = sorted(por_especie.get(sp, []), key=lambda l: (l["posGame"], -facilidade(l), l["min"]))
    fam = familia(sp)
    vs = set().union(*(versoes[s] for s in fam))
    return {
        "id": sp, "nome": nomes[sp], "nacional": nacional[n], "regional": regional.get(n), "tipos": tipos,
        "habilidades": [{"nome": hab_nomes[h], "descricao": hab_desc[h]} for h in habs], "stats": st, "locais": locais,
        "fixos": fixos.get(sp, []), "anterior": anterior.get(sp),
        "evolui": [{"para": p, "como": texto_evolucao(t, v, p), "item": v if v.startswith("ITEM_") else None} for t, v, p in evolucoes.get(sp, [])],
        "familia": fam, "versoes": [v for v in J.VERSOES if v in vs],
        "defesas": {a: efic.get((a, tipos[0]), 1) * (efic.get((a, tipos[1]), 1) if len(tipos) > 1 else 1) for a in TIPOS},
        "captura": dicas(sp, int(campo(c, "catchRate")), tipos, locais, [f for f in fixos.get(sp, []) if f["forma"] in ("Batalha única", "Errante")]), "itensSelvagem": itens_selv,
        "golpes": {"nivel": por_nivel[sp], "maquina": sorted(([maquina[m], f"MOVE_{m}"] for m in tmhm.get(sp, [])), key=lambda x: (x[0][0] == "H", x[0])),
                   "ovo": ovo.get(raiz(sp), []), "tutor": tutor.get(sp, [])},
        "img": R.imagem(sp),
    }


# ---------------------------------------------------------------- quando dá para ter cada um
FASES = ["historia", "posgame", "evento", "troca"]
fixos = defaultdict(list)
for sp, onde_vaga, nv in J.ERRANTES:
    fixos[sp].append({"mapa": None, "local": onde_vaga, "marcador": None, "forma": "Errante", "nivel": nv, "fase": "posgame"})


def fase_especies():
    """A primeira fase em que cada espécie fica disponível: direto, por evolução ou por ovo."""
    fase = {}
    for sp, l in por_especie.items():
        fase[sp] = min(1 if x["posGame"] else 0 for x in l)
    for sp, l in fixos.items():
        fase[sp] = min([FASES.index(x["fase"]) for x in l] + [fase.get(sp, 9)])
    mudou = True
    while mudou:
        mudou = False
        for de, l in evolucoes.items():
            for tipo, _, para in l:
                if tipo in J.SEM_EVOLUCAO:
                    continue
                if de in fase:
                    f = max(fase[de], 3) if tipo.startswith("EVO_TRADE") else fase[de]
                    if nacional[para[8:]] > len(regional) - 1 and nacional[de[8:]] <= len(regional) - 1:
                        f = max(f, FASES.index(J.FASE_NOVOS))
                    if f < fase.get(para, 9):
                        fase[para], mudou = f, True
                f = max(fase.get(para, 9), FASES.index(J.FASE_OVO))
                if para in fase and f < fase.get(de, 9) and "GENDERLESS" not in info[para].replace("MON_GENDERLESS", "GENDERLESS").split(".genderRatio")[1][:30]:
                    fase[de], mudou = f, True  # o ovo volta para a forma inicial
    return {k: FASES[v] for k, v in fase.items()}


def desenhar_e_salvar(tarefa):
    """Roda em outro processo: desenhar todos os mapas em sequência levaria minutos."""
    mid, arq = tarefa
    im = desenhar(layouts[mapas[mid]["layout"]])
    im.quantize(256, dither=Image.Dither.NONE).save(IMG / "mapas" / arq, optimize=True)


def sprites(sp):
    p, frente, y, icone = R.sprite(sp)  # pasta, arquivo, linha do quadro e ícone
    n = R.imagem(sp)
    for var in ("normal", "shiny"):
        colorir(frente, paleta(p / f"{var}.pal"), IMG / "pokemon" / f"{n}_{var}.png", (0, y, 64, y + 64))
    pi = Image.open(icone).getpalette()
    colorir(icone, [tuple(pi[i:i + 3]) for i in range(0, 48, 3)], IMG / "icones" / f"{n}.png", (0, 0, 32, 32))


def fase_marcador(k):
    """Quando a fase do marcador é diferente da do lugar em que ele está."""
    if k.get("item") in J.ITENS_EVENTO:
        return "evento"
    return "posgame" if J.TARDE.search(k["id"]) or J.HAB_POSGAME & set(k["precisa"]) else None


def main():
    for alvo in (*(["img"] if R.IMAGENS_SO_MINHAS and not SO_DADOS else []), "mapas.json", "pokemon.json", "golpes.json", "itens.json"):
        p = SAIDA / alvo
        shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
    (IMG / "mapas").mkdir(parents=True, exist_ok=True)
    cenas, lugar = montar()
    portas, marcas = passagens(), marcadores(Caminhos())
    for mid, l in marcas.items():
        for k in l:
            if "especie" in k:
                fixos[k["especie"]].append({"mapa": mid, "local": nome_mapa(mid), "marcador": k["id"], "forma": k["forma"], "nivel": k["nivel"],
                                            "fase": "posgame" if fase_marcador(k) == "posgame" else fase_marcador(k) or fase_mapa(mid),
                                            **({"pede": trocas[k["especie"]]["pede"], "pedeNome": nomes[trocas[k["especie"]]["pede"]]} if k["forma"] == "Troca com NPC" else {})})
    for l in fixos.values():
        l.sort(key=lambda x: FASES.index(x["fase"]))
    for sp in fixos:
        versoes[sp].add(J.VERSAO)

    proprios = getattr(J, "IMAGEM_PROPRIA", ())  # mapas desenhados à parte quando as versões dividem a pasta
    arquivos = {m: f"{mapas[m]['name'].lower()}{'_' + JOGO if m in proprios else ''}.png" for m in usados}
    desenhar_ja = {m: a for m, a in arquivos.items() if JOGO == J.IMAGENS and not SO_DADOS or not (IMG / "mapas" / a).exists()}
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(desenhar_e_salvar, desenhar_ja.items(), chunksize=8))
    for c in cenas:  # a região inteira, reduzida; apague o arquivo para refazer só ele
        if "visao" in c and (desenhar_ja or not (IMG / "mapas" / c["visao"]).exists()):
            visao = Image.new("RGBA", (c["largura"] * 4, c["altura"] * 4))
            for mid in sorted((m for m in usados if lugar[m][0] == c["id"]), key=lambda m: m not in POR_FORA):
                (_, x, y), (w, h) = lugar[mid], tamanho(mid)
                visao.paste(Image.open(IMG / "mapas" / arquivos[mid]).convert("RGBA").resize((w * 4, h * 4), Image.Resampling.BOX), (x * 4, y * 4))
            visao.save(IMG / "mapas" / c["visao"], optimize=True)
    lista_mapas, ruas = [], {c["id"] for c in cenas if c.get("rua")}
    for mid in usados:
        (cena, x, y), (w, h) = lugar[mid], tamanho(mid)
        lista_mapas.append({"id": mid, "nome": nome_mapa(mid), "curto": (nome_curto(mid) or nome_mapa(mid)) if cena not in ruas else nome_mapa(mid).replace(" (debaixo d'água)", ""),
                            "cena": cena, "x": x, "y": y, "w": w, "h": h, "img": arquivos[mid], "fase": fase_mapa(mid), "escuro": bool(mapas[mid].get("requires_flash")),
                            "marcadores": marcas.get(mid, []), "encontros": por_mapa.get(mid, []), "passagens": portas[mid], **({"sob": True} if mid in POR_FORA else {})})  # sob: sobra por baixo dos vizinhos

    notas = json.loads((SAIDA / "notas.json").read_text(encoding="utf8"))
    for m in lista_mapas:
        m["aviso"] = next((t for r, t in [*R.avisos_areas(), *notas["areas"]] if re.search(r, m["id"])), None)
        for k in m["marcadores"]:
            if fase_marcador(k):
                k["fase"] = fase_marcador(k)

    fase = fase_especies()
    lista = {s for s in fase if fase[s] != "troca" or s[8:] in regional} | {f"SPECIES_{n}" for n in regional if n != "NONE"}
    dados = []
    for s in sorted(lista, key=lambda s: (regional.get(s[8:], 999), nacional[s[8:]])):
        d = especie(s)
        d["fase"] = fase.get(s, "fora")
        if d["fase"] == "fora":
            d["trazer"] = [{"de": x, "nome": nomes[x], "versao": v, "locais": sorted({nome_mapa(m) for (vv, m) in em_outras[x] if vv == v})}
                           for x in d["familia"] for v in J.VERSOES if v != J.VERSAO and any(vv == v for vv, _ in em_outras[x])]
        d["secao"] = "regional" if d["regional"] else "historia" if d["fase"] == "historia" else "posgame"
        dados.append(d)
    # evoluções e pré-evoluções que não entram na lista ainda aparecem na linha evolutiva
    parentes = {s for d in dados for s in d["familia"]} - lista
    for s in [*lista, *parentes]:
        sprites(s)

    usados_i = {k["item"] for l in marcas.values() for k in l if k.get("item") not in (None, "SORTEIO")}
    for i, l in lojas().items():
        if (i.startswith("ITEM_TM") or i.endswith("_STONE")) and i in itens:
            usados_i.add(i)
    usados_i |= {i["item"] for d in dados for i in d["itensSelvagem"]} | {e["item"] for d in dados for e in d["evolui"] if e["item"]}
    usados_i |= {i for n in notas["pokemon"].values() for i in n.get("itens", [])}
    onde, venda = defaultdict(list), lojas()
    COMO = {"item": "", "tm": "", "escondido": "escondido", "berry": "pé de berry", "npc": "com um personagem"}
    for m in lista_mapas:
        for k in m["marcadores"]:
            if k.get("item"):
                onde[k["item"]].append({"local": m["nome"], "mapa": m["id"], "marcador": k["id"], "como": "com um personagem" if k["id"].startswith("NPC_") and k["tipo"] == "tm" else COMO[k["tipo"]]})
    for i, l in venda.items():
        onde[i] += [{"local": nome_mapa(m), "mapa": m, "marcador": None, "como": "à venda" + por} for m, por in dict.fromkeys(l)]
    for d in (d for d in dados if d["locais"]):
        for i in d["itensSelvagem"]:
            onde[i["item"]].append({"local": d["nome"], "mapa": None, "marcador": None, "especie": d["id"], "como": f"segurado, {i['chance']}% dos selvagens"})
    for i in usados_i:
        salvar_icone(i)
    salvar_icone("ITEM_ORAN_BERRY")
    shutil.copy(IMG / "itens" / "oran_berry.png", IMG / "itens" / "sorteio.png")
    mv = {m for d in dados for m in [x[1] for x in d["golpes"]["nivel"]] + [x[1] for x in d["golpes"]["maquina"]] + d["golpes"]["ovo"] + d["golpes"]["tutor"]}
    gravar(SAIDA / "mapas.json", {"jogo": {"versao": J.VERSAO, "versoes": J.VERSOES, "regiao": J.REGIAO, "mostrarFora": J.MOSTRAR_FORA, "imagens": J.IMAGENS, "dayCare": J.DAY_CARE}, "cenas": cenas, "mapas": lista_mapas})
    gravar(SAIDA / "pokemon.json", {"lista": dados, "parentes": [{"id": s, "nome": nomes[s], "img": R.imagem(s), "nacional": nacional[s[8:]],
                                    "evolui": [{"para": p, "como": texto_evolucao(t, v, p), "item": v if v.startswith("ITEM_") and v in usados_i else None} for t, v, p in evolucoes.get(s, [])]} for s in sorted(parentes)],
                                    "eficacia": {a: {d: efic[a, d] for d in TIPOS if (a, d) in efic} for a in TIPOS}})
    gravar(SAIDA / "golpes.json", {m: golpes[m] for m in sorted(mv)})
    gravar(SAIDA / "itens.json", {**{i: {**itens[i], "onde": onde[i], "img": i[5:].lower()} for i in sorted(usados_i)}, "SORTEIO": SORTEIO})
    print("sem tradução:", traduzir(SAIDA) or "nada")
    from collections import Counter
    print(len(cenas), "cenas,", len(lista_mapas), "mapas,", len(dados), "Pokémon,", len(mv), "golpes,", len(usados_i), "itens")
    print(Counter(k["tipo"] for l in marcas.values() for k in l), Counter((d["secao"], d["fase"]) for d in dados), "parentes:", sorted(parentes))
    print("sem caminho exato:", [k["id"] for l in marcas.values() for k in l if not k["exato"]])


if __name__ == "__main__":
    main()
