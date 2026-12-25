"""Leituras e casos especiais do Ruby e do Sapphire (já convertidos para o formato do Emerald)."""
import re
from collections import defaultdict

from comum import BASE, EMERALD, FONTE, J, ler, somar
from mundo import mapas
from regras_emerald import (DEOXYS, DESC_GOLPES, avisos_areas, berry_da_arvore, encontros_extras, golpe_do_item, iniciais, itens,  # noqa: F401
                            maquinas, nota_evolucao, regional, tutor_extra)

IMAGENS_SO_MINHAS = False  # Ruby e Sapphire dividem a pasta
UM_SO = {"MAP_MOSSDEEP_CITY_GYM", "MAP_LITTLEROOT_TOWN_MAYS_HOUSE_1F", "MAP_ROUTE119_WEATHER_INSTITUTE_2F"}  # vários personagens, uma entrega só


def filtrar(mid, curto, alvo):
    if curto == "ROUTE110_TRICK_HOUSE_ENTRANCE":  # prêmio repetido do Trick Master
        return None
    if curto == "LILYCOVE_CITY_DEPARTMENT_STORE_ROOFTOP" or curto == "SOOTOPOLIS_CITY" and "BERRY" in alvo:
        return None
    # o passe, a Luxury Ball e a berry diária são os mesmos nos quatro salões: um marcador só, no primeiro que se alcança
    if curto.endswith("CONTEST_LOBBY") and (alvo == "ITEM_CONTEST_PASS" and "VERDANTURF" not in curto or alvo == "ITEM_LUXURY_BALL" and "LILYCOVE" not in curto):
        return None
    if alvo == "ITEM_ELIXIR" and curto == "SOOTOPOLIS_CITY_HOUSE8":
        return alvo
    return "SORTEIO" if curto == "ROUTE120" and "BERRY" in alvo else alvo


def vendas(mid, t, itens):
    if mid == "MAP_LILYCOVE_CITY_DEPARTMENT_STORE_ROOFTOP":
        return [(i, " na máquina de bebidas") for i in ("ITEM_FRESH_WATER", "ITEM_SODA_POP", "ITEM_LEMONADE")]
    return []


def tabela_vale(rotulo):
    return True


def tmhm():
    saida = {}
    for parte in ler("src/data/pokemon/tmhm_learnsets.h").split("[SPECIES_")[1:]:
        saida["SPECIES_" + re.match(r"\w+", parte).group(0)] = re.findall(r"TMHM\([TH]M\d\d_(\w+)\)", parte)
    return saida


def versoes(grupo, encontros):
    vs, onde = defaultdict(set), defaultdict(dict)
    fontes = {v: FONTE / "convertido" / v.lower() for v in ("Ruby", "Sapphire")} | {"Emerald": EMERALD}
    for v, base in fontes.items():
        _, enc = grupo(base, lambda r: not re.fullmatch(r"gAlteringCave[2-9]", r))
        for e in enc:
            somar(e, v, vs, onde if e["map"] in mapas else None)
        textos = [p.read_text(encoding="utf8") for p in [*(base / "data/maps").glob("*/scripts.inc"), *(base / "data/scripts").glob("*.inc")]]
        for t in textos:
            for sp in re.findall(r"^\s*(?:givemon|setwildbattle|seteventmon|giveegg)\s+(SPECIES_\w+)", t, re.M):
                vs[sp].add(v)
        for sp in re.findall(r"\.species = (SPECIES_\w+)", (base / J.TROCAS).read_text(encoding="utf8")):
            vs[sp].add(v)
        for sp in re.findall(r"SPECIES_\w+", re.search(r"sStarterMon\[STARTER_MON_COUNT\] =\s*\{(.*?)\};", (base / "src/starter_choose.c").read_text(encoding="utf8"), re.S).group(1)):
            vs[sp].add(v)
        vs["SPECIES_FEEBAS"].add(v)
        for sp in re.findall(r"ROAMER_SPECIES (SPECIES_\w+)", (base / "src/roamer.c").read_text(encoding="utf8")) or ["SPECIES_LATIAS", "SPECIES_LATIOS"]:
            vs[sp].add(v)
    return vs, onde


def imagem(sp):
    return sp[8:].lower()


def sprite(sp):
    n = sp[8:].lower()
    p = BASE / "graphics/pokemon" / n
    if n == "unown":
        return p, p / "front_a.png", 0, p / "icon_a.png"
    if n == "castform":
        return p, p / "front_normal_form.png", 0, p / "icon.png"
    return p, p / "front.png", 0, p / "icon.png"
