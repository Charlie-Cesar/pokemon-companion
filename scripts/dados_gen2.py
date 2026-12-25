"""Espécies, golpes, itens, encontros e presentes da segunda geração, lidos de pokegold e pokecrystal."""
import re
from collections import defaultdict

from PIL import Image

import gen2 as G
import icones
import sprite_gb
from asm import num, tela_cgb
from comum import J, titulo
from gen2 import F, MAPAS, mapas, usados

HORAS = ["manhã", "dia", "noite"]


def _texto(corpo):
    """Texto das descrições: junta as linhas da tela."""
    return re.sub(r"\s+", " ", re.sub(r"(?<=\w)- (?=[a-z])", "", " ".join(re.findall(r'"([^"]*)"', corpo)))).replace("@", "").replace("#MON", "Pokémon").replace("#", "Poké ").strip()


# ---------------------------------------------------------------- espécies
_consts_sp = F.constantes("constants/pokemon_constants.asm")
_consts_sp = _consts_sp[_consts_sp.index("BULBASAUR"):_consts_sp.index("CELEBI") + 1]
assert len(_consts_sp) == 251


def limpo(c):
    return {"MR__MIME": "MR_MIME", "FARFETCH_D": "FARFETCHD"}.get(c, c)


def esp(c):
    return "SPECIES_" + limpo(c)


nacional = {limpo(c): i for i, c in enumerate(_consts_sp, 1)}
regional = {limpo(c): i for i, c in enumerate(re.findall(r"^\s*db (\w+)", F.ler("data/pokemon/dex_order_new.asm"), re.M), 1)}
assert len(regional) == 251 and set(regional) == set(nacional)
_nomes = re.findall(r'dname "([^"]*)"', F.ler("data/pokemon/names.asm"))
nomes = {esp(c): titulo(n) for c, n in zip(_consts_sp, _nomes)}
nomes["SPECIES_MR_MIME"] = "Mr. Mime"


def _tipo(t):
    return t.removesuffix("_TYPE")


def _base(c):
    t = F.ler(f"data/pokemon/base_stats/{limpo(c).lower() if c != 'MR__MIME' else 'mr__mime'}.asm" if c != "FARFETCH_D" else "data/pokemon/base_stats/farfetch_d.asm")
    linhas = [re.split(r",\s*", l.strip()[3:].strip()) for l in t.splitlines() if l.strip().startswith("db ")]
    assert linhas[0] == [c], (c, linhas[0])
    hp, atk, dfs, vel, sat, sdf = map(int, linhas[1])
    return {"stats": {"HP": hp, "Attack": atk, "Defense": dfs, "SpAttack": sat, "SpDefense": sdf, "Speed": vel}, "tipos": list(dict.fromkeys(_tipo(x) for x in linhas[2])), "taxa": int(linhas[3][0]),
            "itens": linhas[5], "ovos": re.search(r"dn (EGG_\w+), (EGG_\w+)", t).groups(), "tmhm": re.findall(r"\w+", re.search(r"tmhm\b([^\n]*)", t)[1]) if "tmhm" in t else []}


info = {esp(c): _base(c) for c in _consts_sp}
_evos = F.rotulos("data/pokemon/evos_attacks.asm")
_ponteiros = [a[0] for a in F.macro("data/pokemon/evos_attacks_pointers.asm", "dw")]
evolucoes, por_nivel = {}, {}
for _c, _r in zip(_consts_sp, _ponteiros, strict=True):
    _evo, _nivel = re.split(r"^\s*db 0\s*$", _evos[_r], flags=re.M)[:2]
    _l = []
    for _x in (re.split(r",\s*", x) for x in re.findall(r"db (EVOLVE_\w+.*)", _evo)):
        _v = {"EVOLVE_ITEM": f"ITEM_{_x[1]}", "EVOLVE_TRADE": None if _x[1] == "-1" else f"ITEM_{_x[1]}", "EVOLVE_STAT": "|".join(_x[1:3])}.get(_x[0], _x[1])
        _l.append((_x[0], _v, esp(_x[-1])))
    if _l:
        evolucoes[esp(_c)] = _l
    por_nivel[esp(_c)] = [[int(a), f"MOVE_{m}"] for a, m in re.findall(r"db (\d+), (\w+)", _nivel)]
_ovos = F.rotulos("data/pokemon/egg_moves.asm")
ovo = {esp(c): [f"MOVE_{m}" for m in re.findall(r"db ([A-Z]\w*)", _ovos[r])] for c, r in zip(_consts_sp, [a[0] for a in F.macro("data/pokemon/egg_move_pointers.asm", "dw")], strict=True)}
# 75% sem nada; do resto, 20 em 256 trazem o segundo item
itens_selvagens = {}
for _s, _i in info.items():
    _a, _b = _i["itens"]
    itens_selvagens[_s] = [{"item": f"ITEM_{_a}", "chance": 25}] if _a == _b != "NO_ITEM" else [{"item": f"ITEM_{x}", "chance": n} for x, n in ((_a, 23), (_b, 2)) if x != "NO_ITEM"]
# nestas batalhas o jogo sempre entrega o primeiro item
for _m in ("VermilionCity", "TinTowerRoof", "WhirlIslandLugiaChamber"):
    _s = re.search(r"BATTLETYPE_FORCEITEM\s+loadwildmon (\w+)", F.ler(f"maps/{_m}.asm"))[1]
    if (_i := info[esp(_s)]["itens"][0]) != "NO_ITEM":
        itens_selvagens[esp(_s)] = [{"item": f"ITEM_{_i}", "chance": 100}]

efic = {}
for _a, _d, _x in re.findall(r"db (\w+),\s*(\w+),\s*(\w+)", F.ler("data/types/type_matchups.asm")):
    efic[_tipo(_a), _tipo(_d)] = {"NOT_VERY_EFFECTIVE": 0.5, "SUPER_EFFECTIVE": 2, "NO_EFFECT": 0}[_x]
_tp = [_tipo(x) for x in F.constantes("constants/type_constants.asm") if x not in ("BIRD", "CURSE_TYPE")]
TIPOS, FISICOS = _tp, set(_tp[: _tp.index("FIRE")])
assert len(TIPOS) == 17

# ---------------------------------------------------------------- golpes, com a descrição do próprio jogo
_mov = [m for m in F.constantes("constants/move_constants.asm") if m != "NO_MOVE"]
_mnome = dict(zip(_mov, re.findall(r'li "([^"]*)"', F.ler("data/moves/names.asm"))))
_mdesc = F.rotulos("data/moves/descriptions.asm")
_mponta = re.findall(r"dw (\w+)", _mdesc["MoveDescriptions"])
golpes = {}
for (_m, _ef, _pod, _ti, _ac, _pp, _), _r in zip(F.macro("data/moves/moves.asm", "move"), _mponta):
    golpes[f"MOVE_{_m}"] = {"nome": titulo(_mnome[_m]), "tipo": _tipo(_ti), "poder": 1 if _ef == "EFFECT_STATIC_DAMAGE" and num(_pod) > 1 else num(_pod), "precisao": num(_ac), "pp": num(_pp),
                            "categoria": "Status" if num(_pod) == 0 else "Físico" if _tipo(_ti) in FISICOS else "Especial", "descricao": _texto(_mdesc[_r])}
assert len(golpes) == 251
_consts = F.ler("constants/item_constants.asm")
maquina = {m: f"{s.upper()}{i:02}" for s in ("tm", "hm") for i, m in enumerate(re.findall(rf"^\s*add_{s} (\w+)", _consts, re.M), 1)}
_tutores = re.findall(r"^\s*add_mt (\w+)", _consts, re.M)
tutor = {s: [f"MOVE_{m}" for m in i["tmhm"] if m in _tutores] for s, i in info.items()}


def maquinas(sp):
    return [[maquina[m], f"MOVE_{m}"] for m in info[sp]["tmhm"] if m not in _tutores]


# ---------------------------------------------------------------- itens
NOMES_ITENS = {"S_S_TICKET": "S.S. Ticket", "EXP_SHARE": "Exp. Share", "GUARD_SPEC": "Guard Spec.", "HP_UP": "HP Up", "PP_UP": "PP Up", "THUNDERSTONE": "Thunderstone", "GS_BALL": "GS Ball", "KINGS_ROCK": "King's Rock",
               "RED_APRICORN": "Red Apricorn", "BLU_APRICORN": "Blue Apricorn", "YLW_APRICORN": "Yellow Apricorn", "GRN_APRICORN": "Green Apricorn", "WHT_APRICORN": "White Apricorn", "BLK_APRICORN": "Black Apricorn", "PNK_APRICORN": "Pink Apricorn",
               "PSNCUREBERRY": "PSNCureBerry", "PRZCUREBERRY": "PRZCureBerry", "BLACKBELT_I": "Blackbelt", "RAGECANDYBAR": "RageCandyBar"}
_ids = [m for m in re.findall(r"^\s*const (\w+)", _consts.split("NUM_ITEMS")[0], re.M) if m != "NO_ITEM"]
_inome = re.findall(r'li "([^"]*)"', F.ler("data/items/names.asm"))
_idesc = F.rotulos("data/items/descriptions.asm")
_iponta = re.findall(r"dw (\w+)", _idesc["ItemDescriptions"])
itens = {f"ITEM_{k}": {"nome": NOMES_ITENS.get(k) or titulo(n.replace("#", "Poké")), "descricao": _texto(_idesc[r])} for k, n, r in zip(_ids, _inome, _iponta) if n != "TERU-SAMA"}
for _m, _n in maquina.items():
    itens[f"ITEM_{_n[:2]}_{_m}"] = {"nome": f"{_n} {golpes['MOVE_' + _m]['nome']}", "descricao": f"Ensina {golpes['MOVE_' + _m]['nome']}. {golpes['MOVE_' + _m]['descricao']}"}


def salvar_icone(iid, destino):
    m = re.match(r"ITEM_[TH]M_(\w+)", iid)
    icones.salvar(iid, destino, golpes["MOVE_" + m[1]]["tipo"].replace("CURSE", "GHOST").replace("BUG", "GRASS") if m else None)


def texto_evolucao(tipo, valor, para):
    if tipo == "EVOLVE_STAT":
        nivel, conta = valor.split("|")
        return f"Nível {nivel}, Attack {({'ATK_LT_DEF': 'menor que', 'ATK_GT_DEF': 'maior que', 'ATK_EQ_DEF': 'igual a'}[conta])} Defense"
    return {"EVOLVE_LEVEL": lambda: f"Nível {valor}", "EVOLVE_ITEM": lambda: f"Usar {itens[valor]['nome']}", "EVOLVE_TRADE": lambda: f"Troca segurando {itens[valor]['nome']}" if valor else "Troca",
            "EVOLVE_HAPPINESS": lambda: "Subir de nível com amizade 220 ou mais" + {"TR_ANYTIME": "", "TR_MORNDAY": ", de manhã ou de dia", "TR_NITE": ", de noite"}[valor]}[tipo]()


# ---------------------------------------------------------------- encontros
def _pesos(f, tabela):
    cortes = [0, *(int(a[0]) for a in F.macro("data/wild/probabilities.asm", "mon_prob"))]
    grama = cortes[:8]
    return [b - a for a, b in zip(grama, grama[1:])] if tabela == "grama" else [b - a for a, b in zip([0, *cortes[8:]], cortes[8:])]


GRAMA, AGUA = _pesos(F, "grama"), _pesos(F, "agua")
assert GRAMA == [30, 30, 20, 10, 5, 4, 1] and AGUA == [60, 30, 10], (GRAMA, AGUA)


def _porcento(s):
    """'70 percent + 1' como o montador calcula, de 0 a 255."""
    a, soma = re.match(r"(\d+) percent(?: \+ (\d+))?", s).groups()
    return int(a) * 255 // 100 + int(soma or 0)


def _tabela_grama(texto, macro):
    """{mapa: [manhã, dia, noite]}, cada um com 7 vagas (nível, espécie)."""
    saida = {}
    for m, corpo in re.findall(rf"{macro} (\w+)\n((?:(?!\s*(?:{macro}|end_\w+_wildmons)).*\n)*)", texto):
        mons = re.findall(r"db +(\d+), (\w+)", corpo)
        assert len(mons) == 21, (m, len(mons))
        saida[m] = [mons[0:7], mons[7:14], mons[14:21]]
    return saida


def _tabela_agua(texto):
    return {m: re.findall(r"db +(\d+), (\w+)", c) for m, c in re.findall(r"def_water_wildmons (\w+)\n((?:(?!\s*end_water).*\n)*)", texto)}


_ordem_peixes = [c for c in F.constantes("constants/map_data_constants.asm") if c.startswith("FISHGROUP_")][1:]


def _quando(por_hora):
    """Em que hora do dia aparece, quando muda."""
    if len(set(por_hora)) == 1:
        return None
    if len({x for x in por_hora if x}) == 1:
        l = [h for h, x in zip(HORAS, por_hora) if x]
        return "só de " + " e de ".join(l)
    return ", ".join(f"{h} {_arredonda(x)}%" for h, x in zip(HORAS, por_hora)).replace(".", ",")


def _arredonda(x):
    c = round(x, 1)
    return int(c) if c == int(c) else c


def encontros(f):
    """{mapa: [registro]} de uma versão. As chances vêm dos pesos do próprio jogo, por hora do dia."""
    versao = next(v for v, x in G.FONTES.items() if x is f)
    linhas = defaultdict(dict)

    def por(m, metodo, especie, nivel, peso, horas=(0, 1, 2), ate=None):
        mid = f"MAP_{m}"
        if mid not in mapas or m not in MAPAS[versao]:
            return
        r = linhas[mid].setdefault((metodo, especie), {"metodo": metodo, "especie": esp(especie), "peso": [0, 0, 0], "min": 100, "max": 0})
        for h in horas:
            r["peso"][h] += peso
        r["min"], r["max"] = min(r["min"], nivel), max(r["max"], ate or nivel)

    def andando(m):
        return "Andando" if MAPAS[versao][m]["ambiente"] in ("CAVE", "DUNGEON") and MAPAS[versao][m]["tileset"] != "TILESET_FOREST" else "Grama"

    normal = {}
    for a in ("johto", "kanto"):
        normal |= _tabela_grama(f.ler(f"data/wild/{a}_grass.asm"), "def_grass_wildmons")
    soma = lambda t, sp, h: sum(p for (_, s), p in zip(t[h], GRAMA) if s == sp)
    for m, t in normal.items():
        for h, vagas in enumerate(t):
            for (n, sp), peso in zip(vagas, GRAMA):
                por(m, andando(m), sp, int(n), peso, (h,))
    for a in ("johto", "kanto"):
        for m, l in _tabela_agua(f.ler(f"data/wild/{a}_water.asm")).items():
            assert len(l) == 3, m
            for (n, sp), peso in zip(l, AGUA):
                por(m, "Surf", sp, int(n), peso, ate=int(n) + 4)  # na água o nível varia: até 4 a mais
    # enxames: só entra a espécie que o enxame traz
    for m, t in _tabela_grama(f.ler("data/wild/swarm_grass.asm"), "map_id" if "map_id" in f.ler("data/wild/swarm_grass.asm") else "def_grass_wildmons").items():
        for sp in {s for l in t for _, s in l}:
            if soma(t, sp, 1) - soma(normal[m], sp, 1) >= 20 and soma(normal[m], sp, 1) < 10:
                for h in range(3):
                    for (n, s), peso in zip(t[h], GRAMA):
                        if s == sp:
                            por(m, f"{andando(m)}, em enxame", sp, int(n), peso, (h,))
    for m, l in _tabela_agua(f.ler("data/wild/swarm_water.asm")).items():
        antes = {s for _, s in _tabela_agua(f.ler("data/wild/johto_water.asm"))[m]}
        for (n, sp), peso in zip(l, AGUA):
            if sp not in antes:
                por(m, "Surf, em enxame", sp, int(n), peso, ate=int(n) + 4)

    # pesca
    t = f.ler("data/wild/fish.asm")
    grupos = {}
    for nomes_g, c in re.findall(r"((?:^\.\w+:\s*\n)+)((?:\s+db.*\n?)+)", t, re.M):  # dois nomes seguidos dividem a mesma lista
        vagas = re.findall(r"db +(\d+ percent(?: \+ \d+)?), +(?:time_group (\d+)|(\w+), +(\d+))", c)
        grupos |= {g: [(p, s, n, tg) for p, tg, s, n in vagas] for g in re.findall(r"\w+", nomes_g)}
    linhas_grupo = [[x.strip(".") for x in a[1:]] for a in f.macro("data/wild/fish.asm", "fishgroup")]
    horas = re.findall(r"db +(\w+), +(\d+), +(\w+), +(\d+)", t.split("TimeFishGroups:")[1])
    telefone = "\n".join(f.ler(p.relative_to(f.pasta).as_posix()) for p in (f.pasta / "engine/phone/scripts").glob("*.asm"))

    def fisgar(m, grupo, sufixo="", so=None):
        for vara, tab in zip(("Old Rod", "Good Rod", "Super Rod"), linhas_grupo[_ordem_peixes.index(grupo)], strict=True):
            antes = 0
            for corte, sp, n, tg in grupos[tab]:
                fim = _porcento(corte) + 1
                peso, antes = (fim - antes) / 2.56, fim
                for s, nv, hs in [(sp, n, (0, 1, 2))] if sp else [(horas[int(tg)][0], horas[int(tg)][1], (0, 1)), (horas[int(tg)][2], horas[int(tg)][3], (2,))]:
                    if so in (None, s):
                        por(m, vara + sufixo, s, int(nv), peso, hs)
            assert antes == 256

    for mid in usados:
        m = mid[4:]
        if m in MAPAS[versao] and mid in PESCA and MAPAS[versao][m]["pesca"] != "FISHGROUP_NONE":
            grupo = MAPAS[versao][m]["pesca"]
            fisgar(m, grupo)
            for sp in ("QWILFISH", "REMORAID"):
                if grupo == f"FISHGROUP_{sp}" and f"setval FISHSWARM_{sp}" in telefone:
                    fisgar(m, f"FISHGROUP_{sp}_SWARM", ", em enxame", sp)

    # cabeçada em árvore e pedras quebradas
    rot = f.rotulos("data/wild/treemons.asm")
    conjuntos = dict(zip(re.findall(r"^\s*const (TREEMON_SET_\w+)", f.ler("constants/pokemon_data_constants.asm"), re.M), re.findall(r"dw (\w+)", rot["TreeMons"])))
    corpo_de = {}
    partes = re.split(r"^(\w+):\s*$", f.ler("data/wild/treemons.asm"), flags=re.M)
    for n, c in zip(partes[1::2], partes[2::2]):
        corpo_de[n] = c
    for n, c in reversed(list(zip(partes[1::2], partes[2::2]))):  # dois nomes seguidos dividem a mesma tabela
        ult = c if c.strip() else ult
        corpo_de[n] = ult
    arv, pedras = f.ler("data/wild/treemon_maps.asm").split("RockMonMaps:")
    for bloco, casa, metodos in ((arv, {0x15, 0x1D}, ("Headbutt", "Headbutt, árvore rara")), (pedras, None, ("Rock Smash",))):
        for m, c in re.findall(r"treemon_map (\w+),\s*(\w+)", bloco):
            if c == "TREEMON_SET_NONE" or f"MAP_{m}" not in mapas:
                continue
            if casa:
                if not casa & set(G.mapa(f"MAP_{m}").col):
                    continue
            elif not any(o["mov"] == "SPRITEMOVEDATA_SMASHABLE_ROCK" for o in mapas[f"MAP_{m}"]["objetos"]):
                continue  # Slowpoke Well B1F está na tabela, mas não tem nenhuma pedra que quebre
            tabs = re.split(r"db -1", corpo_de[conjuntos[c]])
            for metodo, tab in zip(metodos, tabs):
                mons = re.findall(r"db +(\d+), (\w+),\s+(\d+)", tab)
                assert sum(int(p) for p, *_ in mons) == 100, (m, metodo)
                for p, sp, n in mons:
                    por(m, metodo, sp, int(n), int(p))
    conc = [(int(p), s, int(a), int(b)) for p, s, a, b in re.findall(r"db +(\d+), (\w+),\s+(\d+), (\d+)", f.ler("data/wild/bug_contest_mons.asm"))]
    assert sum(p for p, *_ in conc) == 100
    for p, sp, a, b in conc:
        por("NATIONAL_PARK", "Bug-Catching Contest", sp, a, p, ate=b)
    return {mid: [{**{k: v for k, v in r.items() if k != "peso"}, "chance": _arredonda(max(r["peso"])), **({"quando": q} if (q := _quando(r["peso"])) else {})} for r in linhas.get(mid, {}).values()] for mid in usados}


PESCA = {mid for mid in usados if mid not in J.SEM_PESCA and G.mapa(mid).da_para_pescar()}

# ---------------------------------------------------------------- presentes, trocas, prêmios e Pokémon fixos
VENDAS = {"FRESH_WATER", "SODA_POP", "LEMONADE"}


def _da_versao(corpo, versao):
    """Gold e Silver dividem os scripts: checkver manda para um lado ou para o outro."""
    m = re.search(r"checkver\n\s*iftrue (\.(?:Silver\w*|RainbowWing))\n", corpo)
    if not m:
        return corpo
    antes, resto = corpo[: m.start()], corpo[m.end():]
    i = re.search(rf"^{re.escape(m[1])}:", resto, re.M).start()
    return antes + (resto[i:] if versao == "Silver" else resto[:i])


def presentes(f):
    """[{mapa, alvo, x, y, forma, nivel, pede, custo}] de uma versão."""
    versao = next(v for v, x in G.FONTES.items() if x is f)
    saida, sem_dono = [], []

    def por(mapa, alvo, x, y, forma=None, nivel=None, **resto):
        if any(s["mapa"] == mapa and s["alvo"] == alvo and s["forma"] == forma and (forma != "Batalha única" or (s["x"], s["y"]) == (x, y)) for s in saida):
            return
        saida.append({"mapa": mapa, "alvo": alvo, "x": x, "y": y, "forma": forma, "nivel": nivel, **resto})

    trocas_npc = dict(zip([c for c in f.constantes("constants/npc_trade_constants.asm") if re.match(r"NPC_TRADE_", c)], [(a[1], a[2]) for a in f.macro("data/events/npc_trades.asm", "npctrade")], strict=True))
    for m, d in MAPAS[versao].items():
        if J.FORA.search(m):
            continue
        rel = f"maps/{d['nome']}.asm"
        valores = {a: num(b) for a, b in re.findall(r"^DEF (\w+)\s+EQU (\d+)", f.ler(rel), re.M)}
        rot = {k: _da_versao(c, versao) for k, c in f.rotulos(rel).items() if not k.startswith("Unused")}
        onde = {}
        for a in f.macro(rel, "coord_event"):
            onde.setdefault(a[3], (num(a[0]), num(a[1])))
        for a in f.macro(rel, "bg_event"):
            onde.setdefault(a[3], (num(a[0]), num(a[1])))
        for a in reversed(f.macro(rel, "object_event")):
            onde[a[11]] = (num(a[0]), num(a[1]))
        chama = {r: [k for k, c in rot.items() if not re.search(r"(MapEvents|MapScripts)$", k) and re.search(rf"\b{r}\b", c)] for r in rot}
        nomes_rot = list(rot)
        for a, b in zip(nomes_rot, nomes_rot[1:]):  # um script pode continuar direto no seguinte
            fim = [l for l in rot[a].splitlines() if l.strip()]
            if fim and re.match(r"\s*(loadmem|opentext|writetext|promptbutton|waitbutton|closetext|waitsfx|faceplayer|special|pause|showemote|applymovement|iffalse|iftrue|setevent|setscene)\b", fim[-1]):
                chama[b].append(a)

        def donos(r):
            visto, fila, achou = {r}, [r], []
            while fila:
                k = fila.pop(0)
                if k in onde:
                    achou.append(onde[k])
                    continue
                novos = [x for x in chama[k] if x not in visto]
                visto |= set(novos)
                fila += novos
            return achou

        for r, c in rot.items():
            for cmd, args in re.findall(r"^\s*(giveitem|verbosegiveitem|verbosegiveitemvar|givepoke|giveegg|loadwildmon|trade|special) +(.*)$", c, re.M):
                a = re.split(r",\s*", args)
                if cmd == "special" and a[0] != "GiveOddEgg" or a[0] == "ITEM_FROM_MEM" or a[0] in VENDAS or (cmd == "loadwildmon" and m == "ROUTE_29"):
                    continue
                lugares = donos(r) or [(num(o[0]), num(o[1])) for c, o in zip(re.findall(r"^\s*const (\w+)", f.ler(rel), re.M), f.macro(rel, "object_event")) if c == J.DONOS.get((m, a[0]), "-")]
                if not lugares:
                    sem_dono.append((m, r, cmd, args))
                    continue
                x, y = lugares[0]
                custo = re.search(rf"{re.escape(args)}\n\s*takecoins (\w+)", c)
                extra = {"custo": valores[custo[1]] if custo[1] in valores else int(custo[1])} if custo else {}
                if cmd == "trade":
                    pede, da = trocas_npc[a[0]]
                    por(m, limpo(da), x, y, "Troca com NPC", None, pede=limpo(pede))
                elif cmd == "special":
                    for sp in dict.fromkeys(re.findall(r"^\s*db ([A-Z]+)\n\s*db NO_ITEM", f.ler("data/events/odd_eggs.asm"), re.M)):
                        por(m, sp, x, y, "Ovo", 5)
                elif cmd == "loadwildmon":
                    for x, y in lugares:
                        por(m, limpo(a[0]), x, y, "Batalha única", int(a[1]))
                elif cmd == "giveegg":
                    por(m, limpo(a[0]), x, y, "Ovo", 5)
                elif cmd == "givepoke":
                    por(m, limpo(a[0]), x, y, "Inicial" if m == "ELMS_LAB" else "Presente", int(a[1]), **extra)
                else:
                    por(m, a[0], x, y, **extra)
    assert not sem_dono, sem_dono
    return saida


def marcadores(mid):
    """[(ident, x, y, alvo, forma, nivel)] do jogo escolhido."""
    curto, saida, quantos = mid[4:], [], defaultdict(int)
    for x, y, i, c in G.itens_do_chao(mid):
        saida.append((f"BOLA_{c or f'{curto}_{x}_{y}'}", x, y, i, None, None))
    for x, y, i, c in G.arvores(mid):
        saida.append((f"FRUTA_{c.removeprefix('FRUITTREE_')}", x, y, i, None, None))
    for x, y, i in G.itens_escondidos(mid):
        if (curto, i) not in J.INALCANCAVEIS:
            saida.append((f"ESCONDIDO_{curto}_{x}_{y}", x, y, i, None, None))
    for p in _meus:
        if p["mapa"] == curto:
            base = f"NPC_{curto}_{p['alvo']}"
            quantos[base] += 1
            saida.append((base + (f"_{quantos[base]}" if quantos[base] > 1 else ""), p["x"], p["y"], p["alvo"], p["forma"], p["nivel"]))
    return saida


_meus = presentes(F)
trocas = {f"SPECIES_{p['alvo']}": f"SPECIES_{p['pede']}" for p in _meus if p["forma"] == "Troca com NPC"}
custos = {f"NPC_{p['mapa']}_{p['alvo']}": p["custo"] for p in _meus if p.get("custo")}


def lojas():
    """{item: [(mapa, como)]} do que é vendido."""
    saida = defaultdict(list)
    tab = F.rotulos("data/items/marts.asm")
    marts = dict(zip([c for c in F.constantes("constants/mart_constants.asm") if c.startswith("MART_")], re.findall(r"dw (\w+)", tab["Marts"]), strict=True))

    def lista(rel, como, mid):
        for i in re.findall(r"^\s*dbw (\w+),", F.ler(rel), re.M):
            saida[f"ITEM_{i}"].append((mid, como))

    for mid in usados:
        rel = f"maps/{mapas[mid]['name']}.asm"
        for tipo, qual in F.macro(rel, "pokemart"):
            if tipo == "MARTTYPE_BARGAIN":
                lista("data/items/bargain_shop.asm", ", segunda de manhã", mid)
            elif tipo == "MARTTYPE_ROOFTOP":
                lista("data/items/rooftop_sale.asm", " no bazar do terraço", mid)
            else:
                for i in re.findall(r"^\s*db ([A-Z]\w+)", tab[marts[qual]], re.M):
                    saida[f"ITEM_{i}"].append((mid, ""))
        for i, *_ in F.macro(rel, "giveitem"):
            if i in VENDAS:
                saida[f"ITEM_{i}"].append((mid, " na máquina"))
    if J.CRYSTAL:
        for i in re.findall(r"^\s*db (\w+), +\d+", F.ler("data/items/buena_prizes.asm"), re.M):
            saida[f"ITEM_{i}"].append(("MAP_RADIO_TOWER_2F", " por pontos do programa da Buena"))
    return saida


# ---------------------------------------------------------------- captura
BOLAS = {"Poké Ball": 1, "Great Ball": 1.5, "Ultra Ball": 2}
STATUS = "Dormindo ou congelado, some uns 4 pontos à chance. Envenenado, queimado ou paralisado não ajuda em nada: é um erro do jogo."


def chance_captura(taxa, bola, hp1=False):
    """Mesma conta do jogo (PokeBallEffect), sem status, para um Pokémon com 100 de HP: cheio, ou com 5."""
    r = min(255, int(taxa * BOLAS[bola]))
    e, c = 300 >> 2, (10 if hp1 else 200) >> 2
    return round((max(1, r * (e - c) // e) + 1) / 256 * 100, 1)


PERIGOS = {"MOVE_TELEPORT": "fugir com Teleport", "MOVE_ROAR": "encerrar a batalha com Roar", "MOVE_WHIRLWIND": "encerrar a batalha com Whirlwind",
           "MOVE_SELFDESTRUCT": "desmaiar usando Selfdestruct", "MOVE_EXPLOSION": "desmaiar usando Explosion"}
_foge = [[esp(x) for x in re.findall(r"^\s*db ([A-Z]\w*)", c, re.M)] for c in re.split(r"db -1", F.ler("data/wild/flee_mons.asm"))]


def facilidade(metodo):
    """Peso do método na hora de escolher o melhor lugar: enxame, concurso e árvore dependem de sorte ou do dia."""
    return next((p for r, p in ((r"enxame|Contest|rara", 0.3), (r"Headbutt|Rock Smash|Rod", 0.5)) if re.search(r, metodo)), 1)


def cuidados_extras(sp, locais):
    for l, n in zip(_foge, ("Em 10% dos turnos, ele", "Em metade dos turnos, ele", "Já no primeiro turno, ele")):
        if sp in l:
            return [f"{n} foge da batalha. Fazer dormir ou prender com Mean Look ou Spider Web impede."]
    return []


# ---------------------------------------------------------------- imagens
def imagem(sp):
    return sp[8:].lower() + ("_silver" if J.VERSAO == "Silver" else "")


def sprites(sp, img):
    c = _consts_sp[nacional[sp[8:]] - 1].lower()
    pasta = F.pasta / "gfx/pokemon" / ("unown_a" if c == "unown" else c)
    arq = next(p for p in (pasta / f"front_{J.VERSAO.lower()}.png", pasta / "front.png") if p.exists())
    im = Image.open(arq).convert("RGB")
    im = im.crop((0, 0, im.width, im.width))  # no Crystal, os quadros da animação vêm um embaixo do outro
    cores = sorted({c for _, c in im.getcolors()}, key=lambda c: -(c[0] * 299 + c[1] * 587 + c[2] * 114))
    if len(cores) < 4:
        cores = sorted({c for _, c in Image.open(arq).convert("RGB").getcolors()}, key=lambda c: -(c[0] * 299 + c[1] * 587 + c[2] * 114))
    assert len(cores) == 4 and cores[0] == (255, 255, 255) and cores[3] == (0, 0, 0), (sp, cores)
    indice = Image.new("L", im.size)
    indice.putdata([cores.index(p) for p in im.getdata()])
    brilho = [tuple(int(x) for x in re.split(r",\s*", l)) for l in re.findall(r"RGB ([\d, ]+)", F.ler(f"gfx/pokemon/{'unown' if c == 'unown' else c}/shiny.pal"))]
    tela = lambda meio: [tela_cgb(31, 31, 31), *(tela_cgb(*x) for x in meio), tela_cgb(0, 0, 0)]
    sprite_gb.salvar(sprite_gb.quadro(indice, tela([[v >> 3 for v in x] for x in cores[1:3]])), imagem(sp), img, sprite_gb.quadro(indice, tela(brilho)))


# ---------------------------------------------------------------- fases
EVOLUI_POR_TROCA, FASE_OVO, COMO_BERRY = {"EVOLVE_TRADE"}, 0, "numa árvore"


def tem_ovo(sp):
    """Se o Day Care aceita a espécie (para gerar o ovo da forma que vem antes)."""
    return info[sp]["ovos"][0] != "EGG_NONE"


def _posgame(mid, ident=""):
    return bool(J.POS_GAME.search(mid) or J.TARDE.search(ident))


_fase_item = {}


def fase_evolucao(tipo, valor):
    """0 se o item da evolução já dá para ter na história, 1 se só depois da Elite Four."""
    if tipo not in ("EVOLVE_ITEM", "EVOLVE_TRADE") or not valor:
        return 0
    if not _fase_item:
        for mid in usados:
            for ident, _, _, alvo, forma, _ in marcadores(mid):
                if not forma:
                    _fase_item[f"ITEM_{alvo}"] = min(_fase_item.get(f"ITEM_{alvo}", 1), int(_posgame(mid, ident)))
        for i, l in lojas().items():
            _fase_item[i] = min(_fase_item.get(i, 1), *(int(_posgame(m)) for m, _ in l))
    return _fase_item.get(valor, 1)


def errantes(versao=None):
    f = G.FONTES[versao or J.VERSAO]
    corpo = re.search(r"^InitRoamMons:(.*?)^\w+:", f.ler("engine/overworld/wildmons.asm"), re.M | re.S)[1]
    nivel = int(re.search(r"ld a, (\d+)", corpo)[1])
    return [(f"SPECIES_{s}", "Rotas de Johto, depois da Burned Tower", nivel, "historia") for s in re.findall(r"ld a, ([A-Z]+)\n\s*ld \[wRoamMon\dSpecies\]", corpo)]


def tipo_item(ident, alvo):
    return "berry" if ident.startswith("FRUTA_") else "item" if ident.startswith("BOLA_") else "npc"
