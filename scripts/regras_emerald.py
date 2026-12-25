"""Leituras e casos especiais que só existem na decompilação do Emerald."""
import re
from collections import defaultdict

from comum import BASE, FONTE, blocos, campo, ler, somar, strings_c, titulo
from mundo import mapas

RUBY = FONTE / "pokeruby"
IMAGENS_SO_MINHAS = True  # nenhum outro jogo usa esta pasta: dá para limpar antes de gerar
DESC_GOLPES = "src/data/text/move_descriptions.h"
DEOXYS = ler("src/pokemon.c").split("sDeoxysBaseStats[] =")[1].split("};")[0]
UM_SO = {"MAP_MOSSDEEP_CITY_GYM", "MAP_LITTLEROOT_TOWN_MAYS_HOUSE_1F"}  # vários personagens, uma entrega só
berry_da_arvore = {a: f"ITEM_{b}" for a, b in re.findall(r"setberrytree (\w+),\s*ITEM_TO_BERRY\(ITEM_(\w+)\)", ler("data/scripts/new_game.inc"))}


def itens():
    desc, lista, codigo = strings_c("src/data/text/item_descriptions.h"), {}, {}
    for iid, corpo in blocos("src/data/items.h", "ITEM_").items():
        nome = re.search(r'\.name = _\("([^"]*)"\)', corpo).group(1)
        lista[iid] = {"nome": titulo(nome), "descricao": desc.get(campo(corpo, "description"), "")}
        codigo[iid] = campo(corpo, "itemId")
    return lista, codigo


def filtrar(mid, curto, alvo):
    """Nome final do que é entregue, ou None para o que não vira marcador."""
    if alvo == "ITEM_CONTEST_PASS" or curto == "ROUTE110_TRICK_HOUSE_ENTRANCE":  # sobra de teste; e prêmio repetido do Trick Master
        return None
    if "EXCHANGE_SERVICE" in curto or curto == "LILYCOVE_CITY_DEPARTMENT_STORE_ROOFTOP":  # compras que se repetem
        return None
    # troca livre por Berry Powder entra só em "onde achar"; berries que dependem do ID do treinador ou de sorteio viram um marcador só
    if curto == "SLATEPORT_CITY" and alvo != "ITEM_POWDER_JAR" or curto == "SOOTOPOLIS_CITY" and "BERRY" in alvo:
        return None
    return "SORTEIO" if curto == "ROUTE120" and "BERRY" in alvo else alvo


def iniciais(por):
    bolsa = next(o for o in mapas["MAP_ROUTE101"]["object_events"] if "BIRCHS_BAG" in o["graphics_id"])
    for sp in re.findall(r"SPECIES_\w+", re.search(r"sStarterMon\[STARTER_MON_COUNT\] =\s*\{(.*?)\};", ler("src/starter_choose.c"), re.S).group(1)):
        por("MAP_ROUTE101", f"NPC_ROUTE101_{sp[8:]}", "fixo", bolsa["x"], bolsa["y"], especie=sp, forma="Inicial", nivel=5)


def vendas(mid, t, itens):
    """[(item, como se paga)] fora do balcão comum."""
    if mid == "MAP_SLATEPORT_CITY":
        return [(i, " por Berry Powder") for i in re.findall(r"setvar VAR_0x8008, (ITEM_\w+)", t)]
    if "EXCHANGE_SERVICE" in mid:
        return [(i, " por Battle Points") for i in dict.fromkeys(re.findall(r"\b(ITEM_\w+)", t)) if i != "ITEM_NONE"]
    return []


def tabela_vale(rotulo):
    """Altering Cave tem 9 tabelas; só a primeira existe sem distribuição por evento."""
    return not re.fullmatch(r"gAlteringCave[2-9]", rotulo)


def encontros_extras(por_especie, por_mapa, nome_mapa):
    for sp, nv, mid in re.findall(r"\{\s*\.species = (SPECIES_\w+),\s*\.moves = \{[^}]*\},\s*\.level = (\d+),\s*\.location = MAP_NUM\((\w+)\)", ler("src/tv.c")):
        por_especie[sp].append({"mapa": mid, "local": nome_mapa(mid), "posGame": True, "metodo": "Surto (anunciado na TV)",
                                "chance": 50, "min": int(nv), "max": int(nv)})
    # Feebas não está nas tabelas: o jogo confere à parte, em 6 casas da Route 119, com qualquer vara
    m = re.search(r"sWildFeebas =\s*\{(\d+), (\d+), SPECIES_FEEBAS\}", ler("src/wild_encounter.c"))
    f = {"metodo": "Pesca especial", "chance": 50, "min": int(m.group(1)), "max": int(m.group(2))}
    por_especie["SPECIES_FEEBAS"].append({"mapa": "MAP_ROUTE119", "local": nome_mapa("MAP_ROUTE119"), "posGame": False, **f})
    por_mapa["MAP_ROUTE119"].append({**f, "especie": "SPECIES_FEEBAS"})


def regional(dex_h, nacional):
    trecho = dex_h[dex_h.index("HOENN_DEX_NONE"):dex_h.index("End of Hoenn Dex")]
    return {n: i for i, n in enumerate(re.findall(r"HOENN_DEX_(\w+),", trecho))}


def maquinas():
    h = ler("include/constants/tms_hms.h")
    tm = re.findall(r"F\((\w+)\)", h.split("#define FOREACH_TM(F)")[1].split("#define")[0])
    hm = re.findall(r"F\((\w+)\)", h.split("#define FOREACH_HM(F)")[1].split("#define")[0])
    return {m: f"TM{i:02}" for i, m in enumerate(tm, 1)} | {m: f"HM{i:02}" for i, m in enumerate(hm, 1)}


def golpe_do_item(itens):
    return {i: "MOVE_" + i[8:] for i in itens if re.match(r"ITEM_[TH]M_(?!CASE)", i)}


def tmhm():
    return {s: re.findall(r"\.(\w+)\s*=\s*TRUE", c) for s, c in re.findall(r"\[(SPECIES_\w+)\]\s*=\s*\{ \.learnset = \{(.*?)\} \}", ler("src/data/pokemon/tmhm_learnsets.h"), re.S)}


def tutor_extra(tutor):
    pass


def versoes(grupo, encontros):
    """({espécie: versões}, {espécie: {(versão, mapa): [mín, máx]}} de Ruby e Sapphire)"""
    vs, em_rs = defaultdict(set), defaultdict(dict)
    _, enc = grupo(RUBY)
    for e in enc:
        v = "Ruby" if e["base_label"].endswith("_Ruby") else "Sapphire" if e["base_label"].endswith("_Sapphire") else None
        assert v, e["base_label"]
        somar(e, v, vs, em_rs)
    for e in encontros:
        somar(e, "Emerald", vs)
    # fixos de Ruby e Sapphire: os scripts do pokeruby usam o mesmo código nas duas, menos no lendário da capa
    for t in [p.read_text(encoding="utf8") for p in [*(RUBY / "data/maps").glob("*/scripts.inc"), RUBY / "data/scripts/static_pokemon.inc", RUBY / "src/starter_choose.c"]]:
        for sp in re.findall(r"(?:givemon|setwildbattle|giveegg)\s+(SPECIES_\w+)|(SPECIES_TREECKO|SPECIES_TORCHIC|SPECIES_MUDKIP)", t):
            sp = sp[0] or sp[1]
            if "_OR_" not in sp:
                vs[sp] |= {"Ruby", "Sapphire"}
    assert "SPECIES_FEEBAS" in (RUBY / "src/wild_encounter.c").read_text(encoding="utf8")
    vs["SPECIES_FEEBAS"] |= {"Ruby", "Sapphire", "Emerald"}
    vs["SPECIES_GROUDON"].add("Ruby")
    vs["SPECIES_KYOGRE"].add("Sapphire")
    for sp in ("SPECIES_LATIAS", "SPECIES_LATIOS"):  # um vaga por Hoenn, o outro vem com o Eon Ticket
        vs[sp] |= {"Ruby", "Sapphire"}
    return vs, em_rs


def nota_evolucao(tipo, nacional):
    return ""


def avisos_areas():
    return []


def imagem(sp):
    return sp[8:].lower()


def sprite(sp):
    p = BASE / "graphics/pokemon" / sp[8:].lower()
    base = p / "normal" if sp == "SPECIES_CASTFORM" else p
    deoxys = sp == "SPECIES_DEOXYS"  # o segundo quadro é a forma Speed, a do Emerald
    return base, base / "anim_front.png", 64 if deoxys else 0, p / ("icon_speed.png" if deoxys else "icon.png")
