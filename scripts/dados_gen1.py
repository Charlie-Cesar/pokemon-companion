"""Espécies, golpes, itens, encontros e presentes da primeira geração, lidos de pokered e pokeyellow."""
import re
from collections import defaultdict

from PIL import Image, ImageDraw

import gen1 as G
import icones
from asm import num
from comum import J, titulo
from gen1 import F, mapas, usados

EM_COMENTARIO = re.compile(r"npctrade (\w+),\s*(\w+),\s*\w+,\s*\"(\w+)\"\s*; used in (\w+)")

# ---------------------------------------------------------------- espécies
_ordem = [m for m in re.findall(r"^\s*const (\w+)", F.ler("constants/pokemon_constants.asm"), re.M) if m not in ("NO_MON",) and not m.startswith("MISSINGNO")]
_dex = re.findall(r"^\s*const DEX_(\w+)", F.ler("constants/pokedex_constants.asm"), re.M)
nacional = {n: i for i, n in enumerate(_dex, 1)}
regional = nacional
ESPECIES = [f"SPECIES_{n}" for n in _dex]
_interna = re.findall(r"^\s*const(?:_skip)?\b[ \t]*(\w*)", F.ler("constants/pokemon_constants.asm").split("NO_MON")[1], re.M)
_nomes = re.findall(r'dname "([^"]*)"', F.ler("data/pokemon/names.asm"))
nomes = {f"SPECIES_{c}": titulo(n) for c, n in zip(_interna, _nomes) if c in nacional}
nomes["SPECIES_MR_MIME"] = "Mr. Mime"
assert len(nomes) == 151, len(nomes)


def _tipo(t):
    return t.removesuffix("_TYPE")


def _base(arq):
    t = F.ler(f"data/pokemon/base_stats/{arq.name}")
    sp = "SPECIES_" + re.search(r"db DEX_(\w+)", t).group(1)
    linhas = [re.split(r",\s*", l.strip()[3:].strip()) for l in t.splitlines() if l.strip().startswith("db ")]
    hp, atk, dfs, vel, esp = map(int, linhas[1])
    return sp, {"stats": {"HP": hp, "Attack": atk, "Defense": dfs, "Special": esp, "Speed": vel}, "tipos": list(dict.fromkeys(_tipo(x) for x in linhas[2])), "taxa": int(linhas[3][0]),
                "inicio": [f"MOVE_{m}" for m in linhas[5] if m != "NO_MOVE"], "tmhm": re.findall(r"\w+", re.search(r"tmhm((?:.|\n)*?)\n\s*(?:db|$)", t).group(1).replace("\\", "")) if "tmhm" in t else [],
                "pic": re.search(r'gfx/pokemon/front/([\w.]+)\.pic', t).group(1)}


info = dict(_base(p) for p in sorted((F.pasta / "data/pokemon/base_stats").glob("*.asm")))
_evos = F.rotulos("data/pokemon/evos_moves.asm")
_ponteiros = re.findall(r"dw (\w+EvosMoves)", _evos["EvosMovesPointerTable"])
evolucoes, por_nivel = {}, {}
for _c, _r in zip(_interna, _ponteiros):
    if _c not in nacional:
        continue
    _evo, _nivel = re.split(r"^\s*db 0\s*$", _evos[_r], flags=re.M)[:2]
    _l = [re.split(r",\s*", x) for x in re.findall(r"db (EVOLVE_\w+.*)", _evo)]
    if _l:
        evolucoes[f"SPECIES_{_c}"] = [(x[0], x[1] if x[0] != "EVOLVE_ITEM" else f"ITEM_{x[1]}", f"SPECIES_{x[-1]}") for x in _l]
    por_nivel[f"SPECIES_{_c}"] = [[1, m] for m in info[f"SPECIES_{_c}"]["inicio"]] + [[int(a), f"MOVE_{m}"] for a, m in re.findall(r"db (\d+), (\w+)", _nivel)]
ovo, tutor, itens_selvagens, habilidades = {}, {}, {}, {}

efic = {}
for _a, _d, _m in re.findall(r"db (\w+),\s*(\w+),\s*(\w+)", F.ler("data/types/type_matchups.asm")):
    efic[_tipo(_a), _tipo(_d)] = {"NOT_VERY_EFFECTIVE": 0.5, "SUPER_EFFECTIVE": 2, "NO_EFFECT": 0}[_m]
_t = F.ler("constants/type_constants.asm")
_tp = [_tipo(x) for x in re.findall(r"^\s*const (\w+)", _t, re.M) if x != "BIRD"]
TIPOS, FISICOS = _tp, set(_tp[: _tp.index("FIRE")])

# ---------------------------------------------------------------- golpes. O jogo não descreve nenhum: o texto sai do código do efeito
_1em = "{} de chance de "
EFEITO = {
    "NO_ADDITIONAL_EFFECT": "Só causa dano.", "POISON_SIDE_EFFECT1": "20% de chance de envenenar.", "POISON_SIDE_EFFECT2": "40% de chance de envenenar.", "DRAIN_HP_EFFECT": "Recupera metade do dano causado.",
    "BURN_SIDE_EFFECT1": "10% de chance de queimar.", "BURN_SIDE_EFFECT2": "30% de chance de queimar.", "FREEZE_SIDE_EFFECT1": "10% de chance de congelar.", "PARALYZE_SIDE_EFFECT1": "10% de chance de paralisar.",
    "PARALYZE_SIDE_EFFECT2": "30% de chance de paralisar.", "EXPLODE_EFFECT": "Quem usa desmaia. Corta a Defense do alvo pela metade na conta do dano.", "DREAM_EATER_EFFECT": "Só funciona em alvo dormindo. Recupera metade do dano causado.",
    "MIRROR_MOVE_EFFECT": "Repete o último golpe usado pelo adversário.", "ATTACK_UP1_EFFECT": "Sobe o Attack em 1 estágio.", "DEFENSE_UP1_EFFECT": "Sobe a Defense em 1 estágio.", "SPECIAL_UP1_EFFECT": "Sobe o Special em 1 estágio.",
    "EVASION_UP1_EFFECT": "Sobe a evasão em 1 estágio.", "PAY_DAY_EFFECT": "Espalha moedas: dinheiro extra depois da batalha.", "SWIFT_EFFECT": "Nunca erra.", "ATTACK_DOWN1_EFFECT": "Baixa o Attack do alvo em 1 estágio.",
    "DEFENSE_DOWN1_EFFECT": "Baixa a Defense do alvo em 1 estágio.", "SPEED_DOWN1_EFFECT": "Baixa a Speed do alvo em 1 estágio.", "ACCURACY_DOWN1_EFFECT": "Baixa a precisão do alvo em 1 estágio.",
    "CONVERSION_EFFECT": "Copia os tipos do adversário.", "HAZE_EFFECT": "Zera as mudanças de atributos dos dois lados e cura o status do adversário.", "BIDE_EFFECT": "Aguenta de 2 a 3 turnos e devolve o dobro do dano recebido.",
    "THRASH_PETAL_DANCE_EFFECT": "Ataca por 3 a 4 turnos sem parar e depois fica confuso.", "SWITCH_AND_TELEPORT_EFFECT": "Encerra a batalha contra um Pokémon selvagem. Contra treinadores, falha.",
    "TWO_TO_FIVE_ATTACKS_EFFECT": "Acerta de 2 a 5 vezes no mesmo turno.", "FLINCH_SIDE_EFFECT1": "10% de chance de fazer o alvo recuar.", "FLINCH_SIDE_EFFECT2": "30% de chance de fazer o alvo recuar.", "SLEEP_EFFECT": "Faz o alvo dormir.",
    "OHKO_EFFECT": "Derruba com um golpe só. Falha se o alvo for mais rápido.", "CHARGE_EFFECT": "Prepara no primeiro turno e ataca no segundo.", "SUPER_FANG_EFFECT": "Tira metade do HP atual do alvo.",
    "TRAPPING_EFFECT": "Prende o alvo por 2 a 5 turnos. Enquanto dura, ele não consegue atacar.", "FLY_EFFECT": "Voa no primeiro turno e ataca no segundo.", "ATTACK_TWICE_EFFECT": "Acerta 2 vezes.", "JUMP_KICK_EFFECT": "Se errar, quem usa perde 1 de HP.",
    "MIST_EFFECT": "Impede que o adversário baixe seus atributos.", "FOCUS_ENERGY_EFFECT": "Deveria aumentar a chance de acerto crítico, mas um erro do jogo faz o contrário: ela diminui.", "RECOIL_EFFECT": "Quem usa perde 1/4 do dano causado.",
    "CONFUSION_EFFECT": "Deixa o alvo confuso.", "ATTACK_UP2_EFFECT": "Sobe o Attack em 2 estágios.", "DEFENSE_UP2_EFFECT": "Sobe a Defense em 2 estágios.", "SPEED_UP2_EFFECT": "Sobe a Speed em 2 estágios.", "SPECIAL_UP2_EFFECT": "Sobe o Special em 2 estágios.",
    "HEAL_EFFECT": "Recupera metade do HP máximo.", "TRANSFORM_EFFECT": "Vira uma cópia do adversário, com os golpes dele.", "DEFENSE_DOWN2_EFFECT": "Baixa a Defense do alvo em 2 estágios.",
    "LIGHT_SCREEN_EFFECT": "Dobra o Special de quem usa contra golpes especiais, até sair da batalha.", "REFLECT_EFFECT": "Dobra a Defense de quem usa contra golpes físicos, até sair da batalha.", "POISON_EFFECT": "Envenena o alvo.", "PARALYZE_EFFECT": "Paralisa o alvo.",
    "ATTACK_DOWN_SIDE_EFFECT": "33% de chance de baixar o Attack do alvo.", "DEFENSE_DOWN_SIDE_EFFECT": "33% de chance de baixar a Defense do alvo.", "SPEED_DOWN_SIDE_EFFECT": "33% de chance de baixar a Speed do alvo.",
    "SPECIAL_DOWN_SIDE_EFFECT": "33% de chance de baixar o Special do alvo.", "CONFUSION_SIDE_EFFECT": "10% de chance de deixar o alvo confuso.", "TWINEEDLE_EFFECT": "Acerta 2 vezes. 20% de chance de envenenar.",
    "SUBSTITUTE_EFFECT": "Gasta 1/4 do HP máximo e cria um boneco que recebe o dano.", "HYPER_BEAM_EFFECT": "Descansa no turno seguinte, menos quando derruba o alvo.", "RAGE_EFFECT": "Não para mais de atacar. O Attack sobe cada vez que leva um golpe.",
    "MIMIC_EFFECT": "Copia um golpe do adversário até o fim da batalha.", "METRONOME_EFFECT": "Usa um golpe sorteado.", "LEECH_SEED_EFFECT": "Todo turno, tira 1/16 do HP do alvo e passa para quem usou.", "SPLASH_EFFECT": "Não faz nada.",
    "DISABLE_EFFECT": "Trava um golpe do adversário por alguns turnos.",
}
ESPECIFICO = {
    "COUNTER": "Devolve o dobro do dano recebido, se o golpe do adversário for do tipo Normal ou Fighting.", "QUICK_ATTACK": "Ataca primeiro.", "TOXIC": "Envenena, e o dano aumenta a cada turno.", "REST": "Dorme por 2 turnos e recupera todo o HP.",
    "SEISMIC_TOSS": "O dano é igual ao nível de quem usa.", "NIGHT_SHADE": "O dano é igual ao nível de quem usa.", "SONICBOOM": "Sempre tira 20 de HP.", "DRAGON_RAGE": "Sempre tira 40 de HP.", "PSYWAVE": "O dano é sorteado, até 1,5 vez o nível de quem usa.",
    "STRUGGLE": "Usado quando acaba o PP de tudo. Quem usa perde metade do dano causado.",
}
_criticos = set(re.findall(r"db (\w+)", F.ler("data/battle/critical_hit_moves.asm"))) - {"-1"}
_mov = re.findall(r"^\s*const (\w+)", F.ler("constants/move_constants.asm").split("NO_MOVE")[1], re.M)
_mnome = dict(zip(_mov, re.findall(r'li "([^"]*)"', F.ler("data/moves/names.asm"))))
golpes = {}
for _m, _ef, _pod, _ti, _ac, _pp in F.macro("data/moves/moves.asm", "move"):
    if _m not in _mnome:
        continue
    _tx = ESPECIFICO.get(_m) or ("Tem chance alta de acerto crítico." if _m in _criticos else EFEITO[_ef])
    golpes[f"MOVE_{_m}"] = {"nome": titulo(_mnome[_m]), "tipo": _tipo(_ti), "poder": num(_pod), "precisao": num(_ac), "pp": num(_pp),
                            "categoria": "Status" if num(_pod) == 0 else "Físico" if _tipo(_ti) in FISICOS else "Especial", "descricao": _tx}
_consts = F.ler("constants/item_constants.asm")
maquina = {m: f"TM{i:02}" for i, m in enumerate(re.findall(r"^\s*add_tm (\w+)", _consts, re.M), 1)} | {m: f"HM{i:02}" for i, m in enumerate(re.findall(r"^\s*add_hm (\w+)", _consts, re.M), 1)}


def maquinas(sp):
    return [[maquina[m], f"MOVE_{m}"] for m in info[sp]["tmhm"] if m != "UNUSED"]


# ---------------------------------------------------------------- itens. O jogo também não descreve: texto a partir do código de cada um
DESC = {
    "MASTER_BALL": "Captura qualquer Pokémon selvagem, sem falhar.", "ULTRA_BALL": "Captura melhor que a Great Ball.", "GREAT_BALL": "Captura melhor que a Poké Ball.", "POKE_BALL": "A bola comum de captura.",
    "TOWN_MAP": "Mostra o mapa da região.", "BICYCLE": "Dobra a velocidade de quem anda.", "MOON_STONE": "Faz evoluir Nidorina, Nidorino, Clefairy e Jigglypuff.", "FIRE_STONE": "Faz evoluir Vulpix, Growlithe e Eevee.",
    "THUNDER_STONE": "Faz evoluir Pikachu e Eevee.", "WATER_STONE": "Faz evoluir Poliwhirl, Shellder, Staryu e Eevee.", "LEAF_STONE": "Faz evoluir Gloom, Weepinbell e Exeggcute.",
    "ANTIDOTE": "Cura envenenamento.", "BURN_HEAL": "Cura queimadura.", "ICE_HEAL": "Descongela.", "AWAKENING": "Acorda.", "PARLYZ_HEAL": "Cura paralisia.", "FULL_HEAL": "Cura qualquer status.",
    "FULL_RESTORE": "Recupera todo o HP e cura qualquer status.", "MAX_POTION": "Recupera todo o HP.", "HYPER_POTION": "Recupera 200 de HP.", "SUPER_POTION": "Recupera 50 de HP.", "POTION": "Recupera 20 de HP.",
    "ESCAPE_ROPE": "Leva de volta ao último Pokémon Center, de dentro de cavernas e prédios fechados.", "REPEL": "Afasta Pokémon selvagens mais fracos que o seu por 100 passos.", "SUPER_REPEL": "Afasta Pokémon selvagens mais fracos que o seu por 200 passos.",
    "MAX_REPEL": "Afasta Pokémon selvagens mais fracos que o seu por 250 passos.", "OLD_AMBER": "O laboratório de Cinnabar Island transforma em Aerodactyl.", "DOME_FOSSIL": "O laboratório de Cinnabar Island transforma em Kabuto.",
    "HELIX_FOSSIL": "O laboratório de Cinnabar Island transforma em Omanyte.", "HP_UP": "Aumenta o HP de um Pokémon.", "PROTEIN": "Aumenta o Attack de um Pokémon.", "IRON": "Aumenta a Defense de um Pokémon.",
    "CARBOS": "Aumenta a Speed de um Pokémon.", "CALCIUM": "Aumenta o Special de um Pokémon.", "RARE_CANDY": "Sobe 1 nível.", "SECRET_KEY": "Abre o ginásio de Cinnabar Island.", "BIKE_VOUCHER": "Troque por uma Bicycle em Cerulean City.",
    "X_ACCURACY": "Nesta batalha, seus golpes não erram.", "CARD_KEY": "Abre as portas da Silph Co.", "NUGGET": "Serve para vender por 5000.", "POKE_DOLL": "Foge de uma batalha contra Pokémon selvagem.",
    "REVIVE": "Reanima com metade do HP.", "MAX_REVIVE": "Reanima com todo o HP.", "GUARD_SPEC": "Nesta batalha, seus atributos não podem ser baixados.",
    "DIRE_HIT": "Deveria aumentar a chance de acerto crítico, mas um erro do jogo faz o contrário.", "FRESH_WATER": "Recupera 50 de HP.", "SODA_POP": "Recupera 60 de HP.", "LEMONADE": "Recupera 80 de HP.",
    "S_S_TICKET": "Passagem para o navio S.S. Anne.", "GOLD_TEETH": "Devolva ao Warden de Fuchsia City para receber a HM04 Strength.", "X_ATTACK": "Sobe o Attack nesta batalha.", "X_DEFEND": "Sobe a Defense nesta batalha.",
    "X_SPEED": "Sobe a Speed nesta batalha.", "X_SPECIAL": "Sobe o Special nesta batalha.", "COIN_CASE": "Guarda as fichas do Game Corner, até 9999.", "OAKS_PARCEL": "Entregue ao Professor Oak para receber a Pokédex.",
    "ITEMFINDER": "Avisa se há um item escondido por perto.", "SILPH_SCOPE": "Revela os fantasmas da Pokémon Tower.", "POKE_FLUTE": "Acorda qualquer Pokémon, até o Snorlax que fecha a estrada.", "LIFT_KEY": "Liga o elevador do Rocket Hideout.",
    "EXP_ALL": "Divide a experiência da batalha com toda a equipe.", "OLD_ROD": "Pesca só Magikarp.", "GOOD_ROD": "Pesca Goldeen e Poliwag.", "SUPER_ROD": "Pesca Pokémon diferentes em cada lugar.",
    "PP_UP": "Aumenta o PP máximo de um golpe.", "ETHER": "Recupera 10 de PP de um golpe.", "MAX_ETHER": "Recupera todo o PP de um golpe.", "ELIXER": "Recupera 10 de PP de todos os golpes.", "MAX_ELIXER": "Recupera todo o PP de todos os golpes.",
}
NOMES_ITENS = {"S_S_TICKET": "S.S. Ticket", "OAKS_PARCEL": "Oak's Parcel", "EXP_ALL": "Exp. All", "THUNDER_STONE": "Thunder Stone", "GUARD_SPEC": "Guard Spec.", "ITEMFINDER": "Itemfinder", "HP_UP": "HP Up", "PP_UP": "PP Up"}
_itens = re.findall(r"^\s*const (\w+)", _consts.split("NUM_ITEMS")[0], re.M)
_inome = dict(zip(_itens[_itens.index("MASTER_BALL"):], re.findall(r'li "([^"]*)"', F.ler("data/items/names.asm"))))
itens = {f"ITEM_{k}": {"nome": NOMES_ITENS.get(k) or titulo(_inome[k]), "descricao": d} for k, d in DESC.items()}
for _m, _n in maquina.items():
    itens[f"ITEM_{_n[:2]}_{_m}"] = {"nome": f"{_n} {golpes['MOVE_' + _m]['nome']}", "descricao": f"Ensina {golpes['MOVE_' + _m]['nome']}. {golpes['MOVE_' + _m]['descricao']}"}


def salvar_icone(iid, destino):
    m = re.match(r"ITEM_[TH]M_(\w+)", iid)
    icones.salvar(iid, destino, golpes["MOVE_" + m.group(1)]["tipo"] if m else None)


def texto_evolucao(tipo, valor, para):
    return {"EVOLVE_LEVEL": f"Nível {valor}", "EVOLVE_ITEM": f"Usar {itens[valor]['nome']}" if tipo == "EVOLVE_ITEM" else "", "EVOLVE_TRADE": "Troca"}[tipo]


# ---------------------------------------------------------------- encontros
PESOS = [int(x) for x in re.findall(r"^\s*wild_chance +(\d+)", F.ler("data/wild/probabilities.asm"), re.M)]
assert sum(PESOS) == 256, PESOS


def encontros(f):
    """{mapa: [registro]} de uma versão. A chance vem dos pesos do próprio jogo, em 256 partes."""
    linhas = defaultdict(dict)

    def por(mid, metodo, especie, nivel, peso):
        r = linhas[mid].setdefault((metodo, especie), {"metodo": metodo, "especie": f"SPECIES_{especie}", "peso": 0, "min": 100, "max": 0})
        r["peso"] += peso
        r["min"], r["max"] = min(r["min"], nivel), max(r["max"], nivel)

    tabelas = {}
    for p in (f.pasta / "data/wild/maps").glob("*.asm"):
        tabelas |= f.rotulos(f"data/wild/maps/{p.name}")
    rotulos = re.findall(r"dw (\w+WildMons)", f.ler("data/wild/grass_water.asm"))
    for c, r in zip([a for a, *_ in f.macro("constants/map_constants.asm", "map_const")], rotulos):
        mid = f"MAP_{c}"
        if mid not in mapas or r == "NothingWildMons":
            continue
        grama, agua = tabelas[r].split("def_water_wildmons")
        rua = mid in G.EXTERNOS or mapas[mid]["tileset"] == "FOREST"
        for corpo, met in ((grama, "Grama" if rua else "Andando"), (agua, "Surf")):
            mons = re.findall(r"db +(\d+), (\w+)", corpo)
            assert len(mons) in (0, 10), (mid, len(mons))
            for (n, sp), peso in zip(mons, PESOS):
                por(mid, met, sp, int(n), peso)
    boa = re.findall(r"db (\d+), (\w+)", f.ler("data/wild/good_rod.asm"))
    pesca = {mid for mid in usados if mid not in J.SEM_PESCA and G.mapa(mid).da_para_pescar()}
    for mid in usados:
        if mid in pesca:
            por(mid, "Old Rod", "MAGIKARP", 5, 256)
            for n, sp in boa:
                por(mid, "Good Rod", sp, int(n), 128)
    t = f.ler("data/wild/super_rod.asm")
    if "SuperRodFishingSlots" in t:  # Yellow: quatro vagas com pesos de 40, 30, 20 e 10%
        cortes = [0, *(int(int(x) * 255 / 100) for x in re.findall(r"cp (\d+) percent", f.ler("engine/items/super_rod.asm"))), 256]
        vagas = {a: list(zip(re.findall(r"[A-Z_]+", resto), re.findall(r"\d+", resto), [b - c for c, b in zip(cortes, cortes[1:])])) for a, resto in re.findall(r"db (\w+), (.*)", t)}
    else:
        grupos = {g: re.findall(r"db +(\d+), +([A-Z_]+)", c) for g, c in re.findall(r"^\.(Group\d+):\n((?:\s+db.*\n?)+)", t, re.M)}
        vagas = {a: [(sp, n, 256 / len(grupos[g])) for n, sp in grupos[g]] for a, g in re.findall(r"dbw (\w+),\s*\.(\w+)", t)}
    for a, l in vagas.items():
        for sp, n, peso in l if f"MAP_{a}" in pesca else ():
            por(f"MAP_{a}", "Super Rod", sp, int(n), peso)
    saida = {}
    for mid in usados:
        saida[mid] = [{**{k: v for k, v in r.items() if k != "peso"}, "chance": int(c) if (c := round(r["peso"] / 2.56, 1)) == int(c) else c} for r in linhas.get(mid, {}).values()]
    return saida


# ---------------------------------------------------------------- presentes, trocas, prêmios e Pokémon fixos
_ESP, _IT = set(_dex), {k[5:] for k in itens}


def presentes(f):
    """[{mapa, alvo, x, y, forma, nivel, pede, custo}] de uma versão."""
    saida = []

    def por(mapa, alvo, x, y, forma=None, nivel=None, **resto):
        if any(s["mapa"] == mapa and s["alvo"] == alvo and s["forma"] == forma and forma != "Batalha única" for s in saida):
            return
        saida.append({"mapa": mapa, "alvo": alvo, "x": x, "y": y, "forma": forma, "nivel": nivel, **resto})

    ordem = [a for a, *_ in f.macro("constants/map_constants.asm", "map_const")]
    usado_em = {m: [] for m in ordem}
    for pede, da, nick, m in EM_COMENTARIO.findall((f.pasta / "data/events/trades.asm").read_text(encoding="utf8")):
        usado_em[m].append((pede, da, nick))
    nomes_mapa = {a[1]: a[0] for p in (f.pasta / "data/maps/headers").glob("*.asm") for a in f.macro(f"data/maps/headers/{p.name}", "map_header")}
    for m in ordem:
        nome = nomes_mapa.get(m)
        if not nome or J.FORA.search(m):
            continue
        t = "\n".join(f.ler(f"scripts/{nome}{s}.asm") for s in ("", "_2", "_3") if (f.pasta / f"scripts/{nome}{s}.asm").exists())
        partes = re.split(r"^(\w+)::?[ \t]*", t, flags=re.M)
        rot = dict(zip(partes[1::2], partes[2::2]))
        textos = dict(re.findall(r"dw_const (\w+),\s+(TEXT_\w+)", t))
        objs = f.macro(f"data/maps/objects/{nome}.asm", "object_event")
        onde = {a[2]: (num(a[0]), num(a[1])) for a in f.macro(f"data/maps/objects/{nome}.asm", "bg_event")} | {a[5]: (num(a[0]), num(a[1])) for a in objs}
        chama = {r: [k for k, c in rot.items() if not re.search(r"(Pointers|Headers?|_Script)$", k) and re.search(rf"\b{r}\b", c)] for r in rot}

        def dono(r):
            visto, fila = {r}, [r]
            while fila:
                k = fila.pop(0)
                if textos.get(k) in onde:
                    return onde[textos[k]]
                novos = [x for x in chama[k] if x not in visto]
                visto |= set(novos)
                fila += novos
            return None

        for a in objs:  # Pokémon parados no mapa
            if len(a) == 8 and a[6] in _ESP:
                por(m, a[6], num(a[0]), num(a[1]), "Batalha única", num(a[7]))
            elif a[2] == "SPRITE_SNORLAX":
                por(m, "SNORLAX", num(a[0]), num(a[1]), "Batalha única", int(re.search(r"SNORLAX\n\s*ld \[wCurOpponent\], a\n\s*ld a, (\d+)", t).group(1)))
        faltam = list(usado_em[m])
        for r, c in rot.items():
            for g in re.finditer(r"call (GiveItem|GivePokemon)\b|OaksAideScript|DoInGameTradeDialogue|TRADE_FOR_(\w+)", c):
                antes, lugar = c[: g.start()], dono(r)
                if "TRADE" in g.group(0) or "Trade" in g.group(0):
                    achado = [x for x in faltam if x[2] == g.group(2)] if g.group(2) else faltam if len(usado_em[m]) == 1 else []
                    for pede, da, nick in achado:
                        por(m, da, *lugar, "Troca com NPC", None, pede=pede)
                        faltam.remove((pede, da, nick))
                    continue
                quer = _ESP if g.group(1) == "GivePokemon" else _IT
                alvo = [(x or y, n) for x, n, y in re.findall(r"lb bc, (\w+), (\d+)|ld a, (\w+)\n", antes) if (x or y) in quer]
                if not alvo:
                    assert m == "CINNABAR_LAB_FOSSIL_ROOM", (m, r)
                    continue
                alvo, n = alvo[-1]
                nivel = int(n or re.findall(r"ld c, (\d+)", antes)[-1]) if quer is _ESP else None
                lugar = lugar or J.DONOS.get((m, alvo)) and onde[J.DONOS[m, alvo]]
                assert lugar, (m, r, alvo)
                por(m, alvo, *lugar, "Presente" if quer is _ESP else None, nivel)
        assert not faltam, (m, faltam)
        if m == "CINNABAR_LAB_FOSSIL_ROOM":
            nv = int(re.search(r"ld c, (\d+)\n\s*call GivePokemon", t).group(1))
            for sp in ("OMANYTE", "KABUTO", "AERODACTYL"):
                assert sp in t + f.ler("engine/events/cinnabar_lab.asm")
                por(m, sp, *onde["TEXT_CINNABARLABFOSSILROOM_SCIENTIST1"], "Presente", nv)
        if m == "OAKS_LAB":
            inicial = re.search(r"DEF STARTER EQU (\w+)", f.ler("constants/pokemon_constants.asm")) if "SCRIPT_OAKSLAB_PLAYER_RECEIVES_PIKACHU" in t else None
            bolas = [a for a in objs if a[2] == "SPRITE_POKE_BALL"]
            if "SCRIPT_OAKSLAB_PLAYER_RECEIVES_PIKACHU" in t:
                alvo = inicial.group(1) if inicial else "PIKACHU"
                por(m, alvo, num(bolas[0][0]), num(bolas[0][1]), "Inicial", 5)
            else:
                for a, sp in zip(bolas, ("CHARMANDER", "SQUIRTLE", "BULBASAUR"), strict=True):
                    assert sp in a[5]
                    por(m, sp, num(a[0]), num(a[1]), "Inicial", 5)
        if m == "GAME_CORNER_PRIZE_ROOM":
            premios = f.rotulos("data/events/prizes.asm")
            niveis = dict(re.findall(r"db (\w+), +(\d+)", f.ler("data/events/prize_mon_levels.asm")))
            for k, balcao in (("Mon1", "1"), ("Mon2", "2"), ("TMs", "3")):
                alvos = re.findall(r"db ([A-Z]\w+)", premios[f"PrizeMenu{k}Entries"])
                custos = re.findall(r"bcd2 (\d+)", premios[f"PrizeMenu{k}Cost"])
                lugar = next(v for t_, v in onde.items() if t_.endswith(f"PRIZE_VENDOR_{balcao}"))
                for alvo, custo in zip(alvos, custos, strict=True):
                    por(m, alvo, *lugar, "Presente" if alvo in _ESP else None, int(niveis[alvo]) if alvo in _ESP else None, custo=int(custo))
    return saida


def marcadores(mid):
    """[(ident, tipo, x, y, resto)] do jogo escolhido."""
    curto, saida, quantos = mid[4:], [], defaultdict(int)
    for o in mapas[mid]["objetos"]:
        if len(o["extra"]) == 1 and o["extra"][0] != "0":
            saida.append((f"BOLA_{o['const']}", o["x"], o["y"], o["extra"][0], None, None))
    for x, y, i in G.escondidos.get(mid, []):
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
    por_nome = {mapas[m]["name"]: m for m in usados}
    for r, c in F.rotulos("data/items/marts.asm").items():
        if r.startswith("Unused"):
            continue
        nome = max((n for n in por_nome if r.startswith(n)), key=len)
        for l in re.findall(r"script_mart (.*)", c):
            for i in re.split(r",\s*", l.strip()):
                saida[f"ITEM_{i}"].append((por_nome[nome], ""))
    for i in ("FRESH_WATER", "SODA_POP", "LEMONADE"):
        assert i in F.ler("data/items/vending_prices.asm")
        saida[f"ITEM_{i}"].append(("MAP_CELADON_MART_ROOF", " na máquina"))
    return saida


# ---------------------------------------------------------------- captura
BOLAS = {"Poké Ball": (255, 12), "Great Ball": (200, 8), "Ultra Ball": (150, 12)}
STATUS = "Dormindo ou congelado, 1 em cada 10 Poké Balls e 1 em cada 6 Ultra Balls pega na hora, sem depender de mais nada. Envenenado, queimado ou paralisado, o efeito é a metade."


def chance_captura(taxa, bola, hp1=False):
    """Mesma conta do jogo (ItemUseBall), sem status, para um Pokémon com 100 de HP: cheio, ou com 5."""
    faixa, fator = BOLAS[bola]
    x = min(255, (100 * 255 // fator) // max(1, (5 if hp1 else 100) // 4))
    return round(min(1, (taxa + 1) / (faixa + 1)) * (x + 1) / 256 * 100, 1)


PERIGOS = {"MOVE_TELEPORT": "fugir com Teleport", "MOVE_ROAR": "encerrar a batalha com Roar", "MOVE_WHIRLWIND": "encerrar a batalha com Whirlwind",
           "MOVE_SELFDESTRUCT": "desmaiar usando Selfdestruct", "MOVE_EXPLOSION": "desmaiar usando Explosion"}

# ---------------------------------------------------------------- imagens
_paletas = dict(zip([f"SPECIES_{x}" for x in _dex], re.findall(r"db (PAL_\w+)", F.ler("data/pokemon/palettes.asm"))[1:]))


def imagem(sp):
    return sp[8:].lower()


def sprites(sp, img):
    im = G.tons(F.pasta / f"gfx/pokemon/front/{info[sp]['pic']}.png")
    fundo = Image.new("L", (im.width + 2, im.height + 2), 0)  # o branco de fora vira transparente; o de dentro do desenho fica
    fundo.paste(im, (1, 1))
    ImageDraw.floodfill(fundo, (0, 0), 9)
    cores, quadro = G.CORES[_paletas[sp]], Image.new("RGBA", (64, 64))
    for y in range(im.height):
        for x in range(im.width):
            c = fundo.getpixel((x + 1, y + 1))
            if c != 9:
                quadro.putpixel((x + (64 - im.width) // 2, y + 60 - im.height), (*cores[c], 255))
    (img / "pokemon").mkdir(parents=True, exist_ok=True)
    (img / "icones").mkdir(parents=True, exist_ok=True)
    quadro.save(img / "pokemon" / f"{imagem(sp)}_normal.png", optimize=True)
    caixa = quadro.getbbox()
    lado = max(caixa[2] - caixa[0], caixa[3] - caixa[1])
    recorte = Image.new("RGBA", (lado, lado))
    recorte.paste(quadro.crop(caixa), ((lado - caixa[2] + caixa[0]) // 2, lado - caixa[3] + caixa[1]))
    recorte.resize((32, 32), Image.Resampling.LANCZOS).save(img / "icones" / f"{imagem(sp)}.png", optimize=True)

# ---------------------------------------------------------------- o que esta geração não tem
EVOLUI_POR_TROCA, FASE_OVO, COMO_BERRY = {"EVOLVE_TRADE"}, 0, ""


def tem_ovo(sp):
    return False


def fase_evolucao(tipo, valor):
    return 0


def errantes(versao=None):
    return []


def tipo_item(ident, alvo):
    return "item" if ident.startswith("BOLA_") or "FOSSIL" in alvo else "npc"


def cuidados_extras(sp, locais):
    return []
