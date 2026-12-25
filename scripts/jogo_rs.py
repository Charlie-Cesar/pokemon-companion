"""O que só vale para o Pokémon Ruby e o Sapphire. Os dois saem da mesma decompilação, passada antes por converter_rs.py."""
import os
import re

JOGO = os.environ["COMPANION_JOGO"]
RUBY_ = JOGO == "ruby"
DAY_CARE = "Route 117"  # onde os ovos nascem
PASTA, DEFINE = f"convertido/{JOGO}", None
VERSAO, VERSOES, REGIAO = JOGO.capitalize(), ["Ruby", "Sapphire", "Emerald"], "Hoenn"
IMAGENS = "ruby"  # mapas, itens e sprites são os mesmos
IMAGEM_PROPRIA = {"MAP_LILYCOVE_CITY", "MAP_CAVE_OF_ORIGIN_B4F"}  # menos estes dois mapas, desenhados à parte em cada versão
MOSTRAR_FORA = False
PRIMARIOS, PALETAS = 512, 6
DESENHO_EMPRESTADO = {}

# ---------------------------------------------------------------- mundo
INICIO = ("MAP_LITTLEROOT_TOWN", 10, 10)
HABILIDADES = ["Cut", "Rock Smash", "Strength", "Surf", "Waterfall", "Dive", "Mach Bike", "Acro Bike", "Devon Scope", "Go-Goggles"]
# salas de batalha, link, bases secretas, mapas que o jogo nunca usa e o esconderijo do time da outra versão
FORA = re.compile(r"UNUSED|PROTOTYPE|SECRET_BASE|BATTLE_COLOSSEUM|RECORD_CORNER|TRADE_CENTER|INSIDE_OF_TRUCK|UNKNOWN_MAP|LINK_CONTEST|EMPTY_MAP|"
                  r"BATTLE_TOWER_(BATTLE_ROOM|CORRIDOR|ELEVATOR)|POKEMON_CENTER_2F|(?<!SLATEPORT_CITY_)CONTEST_HALL|DEPARTMENT_STORE_ELEVATOR|MOSSDEEP_CITY_GAME_CORNER_B1F|"
                  + ("AQUA" if RUBY_ else "MAGMA") + "_HIDEOUT")
SO_NA_OUTRA = re.compile(("AQUA" if RUBY_ else "MAGMA") + "_HIDEOUT")
# mapas que mudam de forma: vale a versão em que tudo está disponível (Mirage Island, Sky Pillar e o lendário da capa)
LAYOUTS = [("MAP_ROUTE130", "LAYOUT_UNREFERENCED_MAP"), ("MAP_ROUTE131", "LAYOUT_UNKNOWN_MAP_08302970"),
           ("MAP_CAVE_OF_ORIGIN_B4F", "LAYOUT_UNKNOWN_MAP_082FF894" if RUBY_ else "LAYOUT_CAVE_OF_ORIGIN_B4F")]
CONEXAO_TROCADA = {}
PRECEDE, IMPLICITAS = {}, set()
MARE = {f"MAP_SHOAL_CAVE_LOW_TIDE_{r}_ROOM": f"MAP_SHOAL_CAVE_HIGH_TIDE_{r}_ROOM" for r in ("ENTRANCE", "INNER")}
LIGACOES = [("MAP_ROUTE112_CABLE_CAR_STATION", "MAP_MT_CHIMNEY_CABLE_CAR_STATION", 6, 7), ("MAP_MT_CHIMNEY_CABLE_CAR_STATION", "MAP_ROUTE112_CABLE_CAR_STATION", 6, 7),
            ("MAP_NEW_MAUVILLE_ENTRANCE", "MAP_NEW_MAUVILLE_INSIDE", None, 0), ("MAP_SHOAL_CAVE_LOW_TIDE_ENTRANCE_ROOM", "MAP_SHOAL_CAVE_HIGH_TIDE_ENTRANCE_ROOM", None, 0),
            ("MAP_ROUTE104_MR_BRINEYS_HOUSE", "MAP_DEWFORD_TOWN", None, 0), ("MAP_DEWFORD_TOWN", "MAP_ROUTE109", None, 0)]
LIGACOES_DIVE, LIGACOES_OCULTAS, EXIGE_LIGACAO = [], None, {}
ELEVADORES = [([f"MAP_LILYCOVE_CITY_DEPARTMENT_STORE_{i}F" for i in range(1, 6)], (2, 1), None)]
CABINES = {}
OBSTACULO = {"OBJ_EVENT_GFX_CUTTABLE_TREE": "Cut", "OBJ_EVENT_GFX_BREAKABLE_ROCK": "Rock Smash", "OBJ_EVENT_GFX_PUSHABLE_BOULDER": "Strength",
             "OBJ_EVENT_GFX_KECLEON_1": "Devon Scope", "OBJ_EVENT_GFX_KECLEON_2": "Devon Scope"}
BARREIRAS = [("ROUTE111", "_(150116|150122)$", "Go-Goggles")]  # gatilhos da tempestade de areia, no chão
PORTAS = {}
SERVE = re.compile(r"SS_TIDAL_CORRIDOR|BATTLE_TOWER_OUTSIDE|SOUTHERN_ISLAND_EXTERIOR|TRICK_HOUSE_PUZZLE\d|SAFARI_ZONE_SOUTHEAST|MUSEUM_2F|HALL_OF_FAME")

# ---------------------------------------------------------------- cenas
CENA, ILHAS = "hoenn", None
SECOES = {"MAPSEC_DYNAMIC": "S.S. Tidal", "MAPSEC_EVIL_TEAM_HIDEOUT": f"{'Magma' if RUBY_ else 'Aqua'} Hideout"}
EVENTO = re.compile(r"SOUTHERN_ISLAND")
POS_GAME = re.compile(r"SKY_PILLAR|BATTLE_TOWER|SS_TIDAL")
INICIAIS = set()
EXIGE_MARCADOR = {}
TARDE = re.compile(r"_(BELDUM|SS_TICKET)$")
HAB_POSGAME = set()
ITENS_EVENTO = {"ITEM_ENIGMA_BERRY"}

# ---------------------------------------------------------------- presentes
IGNORAR = re.compile(r"MysteryGift|MysteryEvent|CableClub|Std_")
# entregas em cenas automáticas, sem dono no mapa: (mapa, número do personagem no mapa, item)
CENAS = [("MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB", "3", "ITEM_POKE_BALL"), ("MAP_MOSSDEEP_CITY_STEVENS_HOUSE", "1", "ITEM_HM_DIVE"),
         ("MAP_RUSTBORO_CITY_DEVON_CORP_3F", "1", "ITEM_LETTER"), ("MAP_RUSTURF_TUNNEL", "1", "ITEM_HM_STRENGTH"),
         ("MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F", "5", "ITEM_SS_TICKET"), ("MAP_BATTLE_TOWER_LOBBY", "1", "SORTEIO")]
TROCAS = "src/data/trade.h"
FASE_OVO = "historia"
FASE_NOVOS = "historia"
SEM_EVOLUCAO = set()
ERRANTES = [("SPECIES_LATIOS" if RUBY_ else "SPECIES_LATIAS", "Vagando pelas rotas de Hoenn", 40)]


def resumir(obrig):
    return obrig
