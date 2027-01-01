"""O que só vale para o Pokémon FireRed e o LeafGreen. Os dois saem da mesma decompilação."""
import os
import re

JOGO = os.environ["COMPANION_JOGO"]
DAY_CARE = "Four Island"  # onde os ovos nascem
PASTA, DEFINE = "pokefirered", JOGO.upper()
VERSAO = {"firered": "FireRed", "leafgreen": "LeafGreen"}[JOGO]
VERSOES, REGIAO = ["FireRed", "LeafGreen"], "Kanto"
IMAGENS = "firered"  # mapas, itens e sprites são os mesmos; só o Deoxys muda
MOSTRAR_FORA = False
PRIMARIOS, PALETAS = 640, 7
DESENHO_EMPRESTADO = {"silph_co": "condominiums"}  # tileset que usa os desenhos e as cores de outro

# ---------------------------------------------------------------- mundo
INICIO = ("MAP_PALLET_TOWN", 10, 10)
INSIGNIAS = ["Boulder Badge", "Cascade Badge", "Thunder Badge", "Rainbow Badge", "Soul Badge", "Marsh Badge", "Volcano Badge", "Earth Badge"]
HABILIDADES = ["Cut", "Rock Smash", "Strength", "Surf", "Waterfall", "Bicycle", "Poké Flute", "Tea", "S.S. Ticket", "Lift Key", "Silph Scope", "Card Key", "Secret Key",
               "Interruptores", "As outras 7 insígnias", "Tri-Pass", "Rainbow Pass", "MysticTicket", "AuroraTicket", *INSIGNIAS]
FORA = re.compile(r"UNUSED|PROTOTYPE|BATTLE_COLOSSEUM|RECORD_CORNER|TRADE_CENTER|UNION_ROOM|SAFFRON_CITY_CONNECTION|POKEMON_CENTER_2F")
# correntes já paradas pelas pedras; túnel já cavado; sala da Trainer Tower já aberta
LAYOUTS = [("MAP_SEAFOAM_ISLANDS_B3F", "LAYOUT_SEAFOAM_ISLANDS_B3F_CURRENT_STOPPED"), ("MAP_SEAFOAM_ISLANDS_B4F", "LAYOUT_SEAFOAM_ISLANDS_B4F_CURRENT_STOPPED"),
           ("MAP_THREE_ISLAND_DUNSPARCE_TUNNEL", "LAYOUT_THREE_ISLAND_DUNSPARCE_TUNNEL_DUG_OUT"), ("MAP_SEVEN_ISLAND_HOUSE_ROOM1", "LAYOUT_SEVEN_ISLAND_HOUSE_ROOM1_DOOR_OPEN")]
CONEXAO_TROCADA = {"MAP_SAFFRON_CITY_CONNECTION": "MAP_SAFFRON_CITY"}  # Saffron vista de fora é um mapa à parte, igual
# o que se consegue antes de quê, para não sugerir um caminho impossível
PRECEDE = {"Cut": ["S.S. Ticket"], "Tea": ["Cut"], "Lift Key": ["Cut"], "Silph Scope": ["Lift Key"], "Poké Flute": ["Silph Scope"], "Surf": ["Poké Flute"], "Strength": ["Poké Flute"],
           "Card Key": ["Tea"], "Interruptores": ["Surf"], "Secret Key": ["Interruptores"], "Volcano Badge": ["Secret Key"], "Rock Smash": ["Volcano Badge"], "Tri-Pass": ["Volcano Badge"],
           "Rainbow Pass": ["Tri-Pass", "As outras 7 insígnias", *INSIGNIAS], "Waterfall": ["Rainbow Pass"], "Bicycle": [], "As outras 7 insígnias": INSIGNIAS[:7],
           "Rainbow Badge": ["Cut"], "Soul Badge": ["Poké Flute"], "Marsh Badge": ["Card Key"], "Earth Badge": ["As outras 7 insígnias"]}
IMPLICITAS = {"S.S. Ticket", "Lift Key", "Silph Scope", "Tea", "Volcano Badge", "Tri-Pass"}
MARE = {}
_PORTO = {n: f"MAP_{n}_ISLAND_HARBOR" for n in ("ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN")}
# Seagallop (src/seagallop.c): a primeira viagem sai de Cinnabar com o Bill, depois da Volcano Badge
LIGACOES = [("MAP_CINNABAR_ISLAND", _PORTO["ONE"], 8, 5)]
LIGACOES += [(_PORTO[a], _PORTO[b], 8, 5) for a in _PORTO for b in _PORTO if a != b]
LIGACOES += [("MAP_VERMILION_CITY", "MAP_NAVEL_ROCK_HARBOR", 8, 5), ("MAP_VERMILION_CITY", "MAP_BIRTH_ISLAND_HARBOR", 8, 5)]
EXIGE_LIGACAO = {("MAP_CINNABAR_ISLAND", _PORTO["ONE"]): ["Volcano Badge"], ("MAP_VERMILION_CITY", "MAP_NAVEL_ROCK_HARBOR"): ["MysticTicket"],
                 ("MAP_VERMILION_CITY", "MAP_BIRTH_ISLAND_HARBOR"): ["AuroraTicket"],
                 **{(_PORTO[a], _PORTO[b]): ["Tri-Pass" if {a, b} <= {"ONE", "TWO", "THREE"} else "Rainbow Pass"] for a in _PORTO for b in _PORTO if a != b}}
LIGACOES_DIVE, LIGACOES_OCULTAS = [], None
ELEVADORES = []
CABINES = {"MAP_ROCKET_HIDEOUT_ELEVATOR": "Lift Key", "MAP_SILPH_CO_ELEVATOR": None, "MAP_CELADON_CITY_DEPARTMENT_STORE_ELEVATOR": None, "MAP_TRAINER_TOWER_ELEVATOR": None}
OBSTACULO = {"OBJ_EVENT_GFX_CUT_TREE": "Cut", "OBJ_EVENT_GFX_ROCK_SMASH_ROCK": "Rock Smash", "OBJ_EVENT_GFX_PUSHABLE_BOULDER": "Strength", "OBJ_EVENT_GFX_SNORLAX": "Poké Flute"}
BARREIRAS = [("MAP_ROUTE5_SOUTH|MAP_ROUTE6_NORTH|MAP_ROUTE7_EAST|MAP_ROUTE8_WEST", "GuardTrigger", "Tea"), ("MAP_VERMILION_CITY", "CheckTicket", "S.S. Ticket"),
             ("POKEMON_TOWER_6F", "MarowakGhost", "Silph Scope"), ("CINNABAR_ISLAND", "GymDoorLocked", "Secret Key"), ("VIRIDIAN_CITY", "GymDoorLocked", "As outras 7 insígnias"),
             ("ROUTE1[68]_", "NeedBike", "Bicycle"), ("ROUTE22_NORTH", "BoulderBadge", "Boulder Badge"),
             *[("ROUTE23", i.replace(" ", ""), i) for i in INSIGNIAS[1:]]]
# {mapa: (o que abre, arquivo do script, rótulos que mudam o chão)}
PORTAS = {
    r"SILPH_CO_\d+F": ("Card Key", "data/scripts/silphco_doors.inc", lambda m: rf"_Close{m.split('_')[-1]}Door"),
    r"POKEMON_MANSION": ("Interruptores", "data/scripts/pokemon_mansion.inc", lambda m: rf"(Press|Reset)Switch_{m.split('_')[-1]}$"),
    r"VICTORY_ROAD": ("Strength", None, lambda m: r"Barrier|Switch"),
    r"SIX_ISLAND_RUIN_VALLEY": ("Cut", None, lambda m: r"OpenDottedHole"),
    r"CINNABAR_ISLAND_GYM|VERMILION_CITY_GYM|ROCKET_HIDEOUT_B[14]F|CELADON_CITY_GAME_CORNER$|MT_EMBER_EXTERIOR|FIVE_ISLAND_MEADOW|FIVE_ISLAND_ROCKET_WAREHOUSE": (None, None, lambda m: r"Open|Remove|Unlock|Beam|Door|Barrier|SetArrows|Poster"),
    r"POKEMON_LEAGUE_\w+_ROOM": (None, "data/scripts/pokemon_league.inc", lambda m: (r"SetDoorOpenLance" if "LANCE" in m else r"SetDoorOpen$") + "|CloseEntry"),
}
SERVE = re.compile(r"SAFARI_ZONE_CENTER$|HALL_OF_FAME|HOUSE_ROOM2")

# ---------------------------------------------------------------- cenas
CENA = "kanto"
# as rotas encostam em SaffronCity_Connection, que é este recorte da cidade de verdade
POR_FORA = {"MAP_SAFFRON_CITY": (10, 7, 48, 40)}
ILHAS = ("sevii", "Sevii Islands", ["MAP_ONE_ISLAND", "MAP_TWO_ISLAND", "MAP_THREE_ISLAND", "MAP_FOUR_ISLAND", "MAP_FIVE_ISLAND", "MAP_SIX_ISLAND", "MAP_SEVEN_ISLAND"])
SECOES = {"MAPSEC_SPECIAL_AREA": "Celadon Dept. Store"}
EVENTO = re.compile(r"BIRTH_ISLAND|NAVEL_ROCK")
POS_GAME = re.compile(r"(FOUR|FIVE|SIX|SEVEN)_ISLAND|CERULEAN_CAVE|RUBY_PATH|TRAINER_TOWER")
HAB_POSGAME = {"Waterfall", "Rainbow Pass"}  # só se consegue depois da Elite Four
EXIGE_MARCADOR = {"NPC_SEAFOAM_ISLANDS_B4F_ARTICUNO": ["Strength"]}  # o mapa é lido com a correnteza já parada, e só Strength a para
TARDE = re.compile(r"_RAINBOW_PASS$|DUNSPARCE_TUNNEL_NUGGET$")
ITENS_EVENTO = set()
SEM_GRAMA = {"MAP_ROUTE21_SOUTH"}  # tem tabela de grama, mas nenhuma casa de grama: a grama fica toda na parte norte

# ---------------------------------------------------------------- presentes
IGNORAR = re.compile(r"MysteryGift|MysteryEvent|CableClub|Std_|TrainerTower|Questlog")
CENAS = [("MAP_ONE_ISLAND_POKEMON_CENTER_1F", "LOCALID_CELIO", "ITEM_TRI_PASS"), ("MAP_ONE_ISLAND_POKEMON_CENTER_1F", "LOCALID_CELIO", "ITEM_METEORITE"),
         ("MAP_VIRIDIAN_CITY_MART", "LOCALID_VIRIDIAN_MART_CLERK", "ITEM_OAKS_PARCEL")]
INICIAIS = {"MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB"}
TROCAS = "src/data/ingame_trades.h"
FASE_OVO = FASE_NOVOS = "posgame"  # Day Care de ovos na Four Island; evoluir para fora dos 151 pede o National Dex
SEM_EVOLUCAO = {"EVO_FRIENDSHIP_DAY", "EVO_FRIENDSHIP_NIGHT", "EVO_BEAUTY"}  # o jogo não tem relógio nem Pokéblock
ERRANTES = [("SPECIES_ENTEI", "Vagando pelas rotas de Kanto, se o inicial foi Bulbasaur", 50), ("SPECIES_SUICUNE", "Vagando pelas rotas de Kanto, se o inicial foi Charmander", 50),
            ("SPECIES_RAIKOU", "Vagando pelas rotas de Kanto, se o inicial foi Squirtle", 50)]


def resumir(obrig):
    """Os guardas da Route 23 conferem as insígnias em ordem: vale dizer quantas, e não o nome de cada uma."""
    tem = [INSIGNIAS.index(h) for h in obrig if h in INSIGNIAS]
    if len(tem) < 2:
        return obrig
    return [h for h in obrig if h not in INSIGNIAS] + [f"{max(tem) + 1} insígnias"]
