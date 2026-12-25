"""Leituras e casos especiais que só existem na decompilação do FireRed e do LeafGreen."""
import re
from collections import defaultdict

from comum import BASE, J, ler, ler_json, somar, titulo

IMAGENS_SO_MINHAS = False  # FireRed e LeafGreen dividem a pasta
DESC_GOLPES = "src/move_descriptions.c"
DEOXYS = ler("src/pokemon.c").split("sDeoxysBaseStats[] =")[1].split("};")[0]
UM_SO = {"MAP_FIVE_ISLAND_MEMORIAL_PILLAR"}  # o mesmo personagem em dois lugares
berry_da_arvore = {}  # Kanto não tem canteiros
APELIDO = dict(re.findall(r"#define (ITEM_[TH]M\d\d_\w+)\s+(ITEM_[TH]M\d\d)\b", ler("include/constants/items.h")))
OUTRA = next(v for v in J.VERSOES if v != J.VERSAO)


def itens():
    lista, codigo = {}, {}
    for i in ler_json("src/data/items.json")["items"]:
        d = i["description_english"].replace("-\\n", "-").replace("\\n", " ").replace("-\n", "-").replace("\n", " ").strip()
        lista[i["itemId"]] = {"nome": titulo(i["english"]), "descricao": re.sub("POKéMON", "Pokémon", d)}
        codigo[i["itemId"]] = i["itemId"]
    return lista, codigo


VENDIDOS = {"CELADON_CITY_DEPARTMENT_STORE_ROOF": ("ITEM_FRESH_WATER", "ITEM_SODA_POP", "ITEM_LEMONADE"),
            "CELADON_CITY_GAME_CORNER_PRIZE_ROOM": ("ITEM_SMOKE_BALL", "ITEM_MIRACLE_SEED", "ITEM_CHARCOAL", "ITEM_MYSTIC_WATER", "ITEM_YELLOW_FLUTE")}


def filtrar(mid, curto, alvo):
    if alvo in VENDIDOS.get(curto, ()) or curto == "CERULEAN_CITY_HOUSE5" and alvo != "ITEM_POWDER_JAR":
        return None
    if curto == "CERULEAN_CITY_HOUSE4":  # berries por Wonder News, que só chegam pelo adaptador sem fio
        return None
    if alvo == "SPECIES_MAROWAK":  # o fantasma da Pokémon Tower não pode ser capturado
        return None
    return APELIDO.get(alvo, alvo)


def iniciais(por):
    pass  # estão no laboratório, como qualquer presente


def vendas(mid, t, itens):
    curto = mid.removeprefix("MAP_")
    if curto == "CERULEAN_CITY_HOUSE5":
        return [(i, " por Berry Powder") for i in re.findall(r"setvar VAR_0x8008, (ITEM_\w+)", t)]
    if curto == "CELADON_CITY_GAME_CORNER_PRIZE_ROOM":
        return [(APELIDO.get(i, i), " por fichas do Game Corner") for i in dict.fromkeys(re.findall(r"setvar VAR_TEMP_1, (ITEM_\w+)", t))]
    return [(i, " na máquina de bebidas") for i in VENDIDOS.get(curto, ())]


def tabela_vale(rotulo):
    """Só a versão pedida, e em Altering Cave só a tabela que existe sem distribuição por evento."""
    return rotulo.endswith("_" + J.VERSAO) and not re.search(r"AlteringCave_[2-9]_", rotulo)


def encontros_extras(por_especie, por_mapa, nome_mapa):
    pass


def regional(dex_h, nacional):
    return {n: i for n, i in nacional.items() if i <= 151}


def maquinas():
    return {m: n for n, m in re.findall(r"#define ITEM_([TH]M\d\d)_(\w+)\s+ITEM_[TH]M\d\d\b", ler("include/constants/items.h"))}


def golpe_do_item(itens):
    return {f"ITEM_{n}": f"MOVE_{m}" for m, n in maquinas().items() if f"ITEM_{n}" in itens}


def tmhm():
    saida = {}
    for parte in ler("src/data/pokemon/tmhm_learnsets.h").split("[SPECIES_")[1:]:
        saida["SPECIES_" + re.match(r"\w+", parte).group(0)] = re.findall(r"TMHM\([TH]M\d\d_(\w+)\)", parte)
    return saida


def tutor_extra(tutor):
    """Os três golpes de Cape Brink ficam fora da tabela, direto no código."""
    corpo = ler("src/party_menu.c").split("static bool8 CanLearnTutorMove")[-1].split("default:")[0]
    for golpe, sp in re.findall(r"case TUTOR_(MOVE_\w+):\s*if \(species == (SPECIES_\w+)\)", corpo):
        tutor[sp] = [*tutor.get(sp, []), golpe]


def versoes(grupo, encontros):
    vs, onde = defaultdict(set), defaultdict(dict)
    _, enc = grupo(None, lambda r: not re.search(r"AlteringCave_[2-9]_", r))
    for e in enc:
        v = e["base_label"].rsplit("_", 1)[1]
        assert v in J.VERSOES, e["base_label"]
        somar(e, v, vs, onde)
    for v in J.VERSOES:
        for p in [*(BASE / "data/maps").glob("*/scripts.inc")]:
            t = ler(p.relative_to(BASE), define=v.upper())
            for a, b in re.findall(r"(?:givemon|setwildbattle|seteventmon|giveegg)\s+(SPECIES_\w+)|setvar (?:VAR_TEMP_1|PLAYER_STARTER_SPECIES), (SPECIES_\w+)", t):
                vs[a or b].add(v)
        for sp in re.findall(r"\.species = (SPECIES_\w+)", ler(J.TROCAS, define=v.upper())):
            vs[sp].add(v)
        for sp, *_ in J.ERRANTES:
            vs[sp].add(v)
    return vs, onde


def nota_evolucao(tipo, nacional):
    if tipo in J.SEM_EVOLUCAO:
        return ". Não acontece neste jogo"
    return ", com o National Dex" if nacional > 151 else ""


LETRAS = re.findall(r"\{([\d, ]+)\}", ler("src/wild_encounter.c").split("sUnownLetterSlots[][LAND_WILD_COUNT] = {")[1].split("};")[0])
CAMARAS = ["MONEAN", "LIPTOO", "WEEPTH", "DILFORD", "SCUFIB", "RIXY", "VIAPOIS"]
TAXA_TERRA = (20, 20, 10, 10, 10, 10, 5, 5, 4, 4, 1, 1)


def avisos_areas():
    saida = []
    for nome, vagas in zip(CAMARAS, LETRAS, strict=True):
        soma = defaultdict(int)
        for letra, taxa in zip(map(int, vagas.replace(" ", "").strip(",").split(",")), TAXA_TERRA, strict=True):
            soma["ABCDEFGHIJKLMNOPQRSTUVWXYZ!?"[letra]] += taxa
        saida.append([f"{nome}_CHAMBER", "Os Unown só aparecem depois do quebra-cabeça de pedras de Tanoby Key, em Sevault Canyon. Letras daqui: "
                      + ", ".join(f"{k} ({v}%)" for k, v in sorted(soma.items(), key=lambda x: -x[1])) + "."])
    return saida


def imagem(sp):
    n = sp[8:].lower()
    return f"deoxys_{'attack' if J.VERSAO == 'FireRed' else 'defense'}" if n == "deoxys" else n


def sprite(sp):
    n = sp[8:].lower()
    p = BASE / "graphics/pokemon" / n
    if n == "deoxys":  # o segundo quadro é a forma própria da versão; o primeiro é a comum
        ataque = J.VERSAO == "FireRed"
        return p, p / ("front.png" if ataque else "front_def.png"), 64, p / f"icon_{'attack' if ataque else 'defense'}.png"
    base = p / "a" if n == "unown" else p / "normal" if n == "castform" else p
    return p if n == "unown" else base, base / "front.png", 0, (base if n == "unown" else p) / "icon.png"
