"""O que só vale para o Pokémon Emerald. O resto do gerador é igual para todos os jogos da Geração III."""
import re

DAY_CARE = "Route 117"  # onde os ovos nascem
PASTA, DEFINE = "pokeemerald", None
VERSAO, VERSOES, REGIAO = "Emerald", ["Ruby", "Sapphire", "Emerald"], "Hoenn"
IMAGENS = "emerald"  # pasta de dados/ onde ficam as imagens
MOSTRAR_FORA = True  # quem não dá para ter no jogo já começa aparecendo na Pokédex
PRIMARIOS, PALETAS = 512, 6  # quantos blocos e paletas são do tileset principal
DESENHO_EMPRESTADO = {}  # tileset que usa os desenhos e as cores de outro

# ---------------------------------------------------------------- mundo
INICIO = ("MAP_LITTLEROOT_TOWN", 10, 10)
HABILIDADES = ["Cut", "Rock Smash", "Strength", "Surf", "Waterfall", "Dive", "Mach Bike", "Acro Bike", "Devon Scope", "Go-Goggles"]
# salas de batalha, link, bases secretas e mapas que o jogo nunca usa
FORA = re.compile(r"UNUSED|PROTOTYPE|SECRET_BASE|BATTLE_COLOSSEUM|RECORD_CORNER|TRADE_CENTER|UNION_ROOM|INSIDE_OF_TRUCK|BATTLE_PYRAMID_SQUARE|"
                  r"MOSSDEEP_CITY_GAME_CORNER_B1F|BATTLE_FRONTIER_BATTLE_(?!\w+_LOBBY)|BATTLE_TENT_(CORRIDOR|BATTLE_ROOM)|POKEMON_CENTER_2F|POKEMON_LEAGUE_2F|CONTEST_HALL|TRAINER_HILL_([1-4]F|ELEVATOR)|"
                  r"DEPARTMENT_STORE_ELEVATOR|CAVE_OF_ORIGIN_UNUSED")
# mapas que mudam de forma: vale a versão em que tudo está disponível
LAYOUTS = [("MAP_ROUTE130", "LAYOUT_ROUTE130_MIRAGE_ISLAND"), ("MAP_ROUTE131", "LAYOUT_ROUTE131_SKY_PILLAR"),
           ("MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB", "LAYOUT_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB_WITH_TABLE")]
# maré alta: o jogo só troca o desenho das duas primeiras salas; aqui viram mapas à parte, com as mesmas passagens
CONEXAO_TROCADA = {}
PRECEDE, IMPLICITAS = {}, set()  # o que se consegue antes de quê; o que não precisa ser repetido
MARE = {f"MAP_SHOAL_CAVE_LOW_TIDE_{r}_ROOM": f"MAP_SHOAL_CAVE_HIGH_TIDE_{r}_ROOM" for r in ("ENTRANCE", "INNER")}
# ligações que o jogo faz por código, e não pelo mapa
LIGACOES = [("MAP_ROUTE112_CABLE_CAR_STATION", "MAP_MT_CHIMNEY_CABLE_CAR_STATION", 6, 7), ("MAP_MT_CHIMNEY_CABLE_CAR_STATION", "MAP_ROUTE112_CABLE_CAR_STATION", 6, 7),
            ("MAP_TRAINER_HILL_ENTRANCE", "MAP_TRAINER_HILL_ROOF", 15, 5), ("MAP_SKY_PILLAR_OUTSIDE", "MAP_SKY_PILLAR_1F", None, 0),
            ("MAP_NEW_MAUVILLE_ENTRANCE", "MAP_NEW_MAUVILLE_INSIDE", None, 0), ("MAP_SHOAL_CAVE_LOW_TIDE_ENTRANCE_ROOM", "MAP_SHOAL_CAVE_HIGH_TIDE_ENTRANCE_ROOM", None, 0)]
# o barco do Mr. Briney leva a Dewford e a Slateport logo no começo
LIGACOES += [("MAP_ROUTE104_MR_BRINEYS_HOUSE", "MAP_DEWFORD_TOWN", None, 0), ("MAP_DEWFORD_TOWN", "MAP_ROUTE109", None, 0)]
# buracos do mar que só existem durante o clima anormal (Marine Cave e Terra Cave)
LIGACOES += [("MAP_ROUTE116", "MAP_TERRA_CAVE_ENTRANCE", None, 0)]
LIGACOES_DIVE = [(f"MAP_ROUTE{n}", f"MAP_UNDERWATER_ROUTE{n}", None, 0) for n in (105, 125, 127, 129)]
LIGACOES_OCULTAS = re.compile("ROUTE116")  # servem para calcular o caminho, mas não aparecem como passagem
EXIGE_LIGACAO = {}
# a loja usa elevador
ELEVADORES = [([f"MAP_LILYCOVE_CITY_DEPARTMENT_STORE_{i}F" for i in range(1, 6)], (2, 1), None)]
CABINES = {}
OBSTACULO = {"OBJ_EVENT_GFX_CUTTABLE_TREE": "Cut", "OBJ_EVENT_GFX_BREAKABLE_ROCK": "Rock Smash", "OBJ_EVENT_GFX_PUSHABLE_BOULDER": "Strength",
             "OBJ_EVENT_GFX_KECLEON": "Devon Scope", "OBJ_EVENT_GFX_KECLEON_BRIDGE_SHADOW": "Devon Scope"}
BARREIRAS = [("", "SandstormTrigger", "Go-Goggles")]  # (mapa, gatilho no chão, o que libera)
PORTAS = {}  # mapas em que scripts abrem portas: {regex do mapa: o que abre}
# só estas servem de caminho; cenas que levam o jogador de volta a um lugar já visitado ficam de fora
SERVE = re.compile(r"SS_TIDAL_CORRIDOR|BATTLE_FRONTIER_OUTSIDE_WEST|SOUTHERN_ISLAND_EXTERIOR|(BIRTH_ISLAND|NAVEL_ROCK)_HARBOR|FARAWAY_ISLAND_ENTRANCE|"
                   r"TRICK_HOUSE_PUZZLE\d|SAFARI_ZONE_SOUTH$|MUSEUM_2F|MYSTERY_EVENTS_HOUSE_B1F|HALL_OF_FAME")

# ---------------------------------------------------------------- cenas
CENA, ILHAS = "hoenn", None
# a Route 103 tem duas linhas a mais embaixo do que os vizinhos contam (em Ruby ela tem 20)
POR_FORA = {"MAP_ROUTE103": (0, 0, 80, 20)}
SECOES = {"MAPSEC_DYNAMIC": "S.S. Tidal"}
EVENTO = re.compile(r"SOUTHERN_ISLAND|BIRTH_ISLAND|FARAWAY_ISLAND|NAVEL_ROCK")
POS_GAME = re.compile(r"SAFARI_ZONE_(NORTHEAST|SOUTHEAST)|ALTERING_CAVE|DESERT_UNDERPASS|ARTISAN_CAVE|BATTLE_FRONTIER|SS_TIDAL|TRAINER_HILL|"
                      r"METEOR_FALLS_STEVENS_CAVE|MARINE_CAVE|TERRA_CAVE")
# marcadores que só abrem depois da Elite Four em lugares que já se visita antes
INICIAIS = set()  # mapas em que o Pokémon recebido é o inicial
EXIGE_MARCADOR = {}
TARDE = re.compile(r"_(BELDUM|CHIKORITA|CYNDAQUIL|TOTODILE|SS_TICKET)$")
HAB_POSGAME = set()
ITENS_EVENTO = {"ITEM_ENIGMA_BERRY"}

# ---------------------------------------------------------------- presentes
IGNORAR = re.compile(r"MysteryGift|MysteryEvent|CableClub|Std_|BattlePyramid|TrainerHill|ContestHall")
# entregas em cenas automáticas, sem dono no mapa: posição lida da própria cena
CENAS = [
    ("MAP_LAVARIDGE_TOWN", "LOCALID_LAVARIDGE_RIVAL", "ITEM_GO_GOGGLES"),
    ("MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB", "LOCALID_BIRCHS_LAB_RIVAL", "ITEM_POKE_BALL"),
    ("MAP_MOSSDEEP_CITY_STEVENS_HOUSE", "LOCALID_STEVENS_HOUSE_STEVEN", "ITEM_HM_DIVE"),
    ("MAP_PETALBURG_CITY_WALLYS_HOUSE", "LOCALID_WALLYS_HOUSE_WALLYS_DAD", "ITEM_HM_SURF"),
    ("MAP_RUSTBORO_CITY_DEVON_CORP_3F", None, "ITEM_LETTER"),
    ("MAP_RUSTURF_TUNNEL", "LOCALID_RUSTURF_TUNNEL_WANDAS_BF", "ITEM_HM_STRENGTH"),
    ("MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F", "LOCALID_PLAYERS_HOUSE_1F_DAD", "ITEM_SS_TICKET"),
    ("MAP_BATTLE_FRONTIER_OUTSIDE_EAST", "LOCALID_FRONTIER_SUDOWOODO", "SPECIES_SUDOWOODO"),
]
TROCAS = "src/data/trade.h"
FASE_OVO = "historia"  # quando o Day Care começa a dar ovos
FASE_NOVOS = "historia"  # quando dá para evoluir para espécies de fora da região
SEM_EVOLUCAO = set()  # formas de evoluir que não funcionam neste jogo
ERRANTES = [("SPECIES_LATIAS", "Vagando pelas rotas de Hoenn", 40), ("SPECIES_LATIOS", "Vagando pelas rotas de Hoenn", 40)]


def resumir(obrig):
    return obrig
