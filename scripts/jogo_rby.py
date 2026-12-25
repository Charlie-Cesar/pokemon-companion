"""O que só vale para o Pokémon Red, o Blue e o Yellow. Red e Blue saem da mesma decompilação."""
import os
import re

JOGO = os.environ["COMPANION_JOGO"]
GERACAO, MOTOR, MUNDO = 1, "gen1", "mundo_gb"
DAY_CARE = None  # não existem ovos na primeira geração
PASTA, DEFINE = "pokeyellow" if JOGO == "yellow" else "pokered", None
VERSAO, VERSOES, REGIAO = JOGO.capitalize(), ["Red", "Blue", "Yellow"], "Kanto"
FONTES = {"Red": ("pokered", "_RED"), "Blue": ("pokered", "_BLUE"), "Yellow": ("pokeyellow", "_YELLOW")}
IMAGENS = "yellow" if JOGO == "yellow" else "red"  # Red e Blue têm os mesmos mapas e desenhos
MOSTRAR_FORA = False

# ---------------------------------------------------------------- mundo
INICIO = ("MAP_PALLET_TOWN", 5, 6)
INSIGNIAS = ["Boulder Badge", "Cascade Badge", "Thunder Badge", "Rainbow Badge", "Soul Badge", "Marsh Badge", "Volcano Badge", "Earth Badge"]
HABILIDADES = ["Cut", "Strength", "Surf", "Bicycle", "Poké Flute", "Bebida", "S.S. Ticket", "Lift Key", "Silph Scope", "Card Key", "Secret Key", "As outras 7 insígnias", *INSIGNIAS]
FORA = re.compile(r"UNUSED|_COPY$|TRADE_CENTER|COLOSSEUM")
PRECEDE = {"Cut": ["S.S. Ticket"], "Bebida": ["Cut"], "Lift Key": ["Cut"], "Silph Scope": ["Lift Key"], "Poké Flute": ["Silph Scope"], "Surf": ["Poké Flute"], "Strength": ["Poké Flute"],
           "Card Key": ["Bebida", "Poké Flute"], "Secret Key": ["Surf"], "Volcano Badge": ["Secret Key"], "As outras 7 insígnias": INSIGNIAS[:7], "Rainbow Badge": ["Cut"],
           "Soul Badge": ["Poké Flute"], "Marsh Badge": ["Card Key"], "Earth Badge": ["As outras 7 insígnias"]}
IMPLICITAS = {"S.S. Ticket", "Lift Key", "Silph Scope", "Bebida", "Volcano Badge"}
MARE, LIGACOES, LIGACOES_DIVE, LIGACOES_OCULTAS = {}, [], [], None
OBSTACULO = {"SPRITE_BOULDER": "Strength", "SPRITE_SNORLAX": "Poké Flute"}
_GUARDAS = {35: 7, 56: 6, 85: 5, 96: 4, 105: 3, 119: 2, 136: 1}  # Route23GuardsYCoords: a insígnia que cada um confere
# {mapa: (passa sem?, o que é preciso)}
BARREIRAS = {
    "ROUTE_5_GATE": (lambda x, y: y == 3, "Bebida"), "ROUTE_6_GATE": (lambda x, y: y == 2, "Bebida"), "ROUTE_7_GATE": (lambda x, y: x == 3, "Bebida"), "ROUTE_8_GATE": (lambda x, y: x == 2, "Bebida"),
    "VERMILION_CITY": (lambda x, y: (x, y) == (18, 30), "S.S. Ticket"), "POKEMON_TOWER_6F": (lambda x, y: (x, y) == (10, 16), "Silph Scope"),
    "SAFFRON_CITY": (lambda x, y: (x, y) == (18, 21), "Poké Flute"),  # o Rocket da porta da Silph Co. só sai depois que Mr. Fuji é salvo, e é ele quem dá a flauta
    "CINNABAR_ISLAND": (lambda x, y: (x, y) == (18, 4), "Secret Key"), "VIRIDIAN_CITY": (lambda x, y: (x, y) == (32, 8), "As outras 7 insígnias"),
    "ROUTE_16_GATE_1F": (lambda x, y: x == 4 and 7 <= y <= 10, "Bicycle"), "ROUTE_18_GATE_1F": (lambda x, y: x == 4 and 3 <= y <= 6, "Bicycle"),
    "ROUTE_22_GATE": (lambda x, y: y == 2, "Boulder Badge"),
}
BARREIRAS_LINHA = {"ROUTE_23": [(lambda x, y, k=k: y == k and (k != 35 or x < 14), INSIGNIAS[i]) for k, i in _GUARDAS.items()]}
# blocos que um script troca: (o que abre, blocos que podem aparecer ali)
PORTAS = {
    r"^SILPH_CO_([2-9]|10)F": ("Card Key", (0x0E, 0x54, 0x5F)), r"^SILPH_CO_11F": ("Card Key", (0x20,)), r"^POKEMON_MANSION": (None, (0x0E,)), r"^VICTORY_ROAD_[123]F": ("Strength", (0x1D, 0x15)), r"^ROCKET_HIDEOUT_B[14]F": (None, (0x0E,)),
    r"^VERMILION_GYM": (None, (0x05,)), r"^(LORELEIS|BRUNOS)_ROOM": (None, (0x05,)), r"^AGATHAS_ROOM": (None, (0x0E,)), r"^LANCES_ROOM": (None, (0x31, 0x32)), r"^GAME_CORNER$": (None, (0x43,)),
}
PORTAS_CINNABAR = (0x0E,)
# o elevador do Rocket Hideout só anda com a Lift Key
CABINES = {"ROCKET_HIDEOUT_ELEVATOR": "Lift Key", "SILPH_CO_ELEVATOR": None, "CELADON_MART_ELEVATOR": None}

# ---------------------------------------------------------------- cenas
CENA, ILHAS, SECOES = "kanto", None, {}
EVENTO = re.compile(r"^$")
POS_GAME = re.compile(r"CERULEAN_CAVE")
HAB_POSGAME, ITENS_EVENTO, TARDE = set(), set(), re.compile(r"^$")
EXIGE_MARCADOR = {"NPC_SEAFOAM_ISLANDS_B4F_ARTICUNO": ["Strength"],  # o mapa é lido com a correnteza já parada, e só Strength a para
                  "NPC_ROUTE_12_SNORLAX": ["Poké Flute"], "NPC_ROUTE_16_SNORLAX": ["Poké Flute"]}
LUGAR = {"MT.MOON": "Mt. Moon", "S.S.ANNE": "S.S. Anne", "#MON LEAGUE": "Pokémon League", "#MON TOWER": "Pokémon Tower", "<PKMN> MANSION": "Pokémon Mansion", "ROCKET HQ": "Rocket Hideout",
         "DIGLETT's CAVE": "Diglett's Cave", "SILPH CO.": "Silph Co.", "SEA ROUTE 19": "Route 19", "SEA ROUTE 20": "Route 20", "SEA ROUTE 21": "Route 21", "SEA COTTAGE": "Route 25"}
SECAO = {"SILPH_CO_1F": "Silph Co.", "ROCK_TUNNEL_POKECENTER": "Route 10", "INDIGO_PLATEAU_LOBBY": "Pokémon League", "SAFARI_ZONE_GATE": "Safari Zone"}
CURTO = {
    "REDS_HOUSE_1F": "Sua casa, 1F", "REDS_HOUSE_2F": "Sua casa, 2F", "BLUES_HOUSE": "Casa do rival", "OAKS_LAB": "Oak's Lab", "DIGLETTS_CAVE_ROUTE_2": "Entrada da Diglett's Cave",
    "DIGLETTS_CAVE_ROUTE_11": "Entrada da Diglett's Cave", "VIRIDIAN_FOREST_NORTH_GATE": "Viridian Forest North Gate", "VIRIDIAN_FOREST_SOUTH_GATE": "Viridian Forest South Gate",
    "MT_MOON_POKECENTER": "Pokémon Center", "ROCK_TUNNEL_POKECENTER": "Pokémon Center", "BILLS_HOUSE": "Bill's House", "FUCHSIA_BILLS_GRANDPAS_HOUSE": "Bill's Grandpa's House",
    "LANCES_ROOM": "Lance's Room", "LORELEIS_ROOM": "Lorelei's Room", "BRUNOS_ROOM": "Bruno's Room", "AGATHAS_ROOM": "Agatha's Room", "CHAMPIONS_ROOM": "Champion's Room",
    "INDIGO_PLATEAU_LOBBY": "Lobby", "MR_FUJIS_HOUSE": "Mr. Fuji's House", "MR_PSYCHICS_HOUSE": "Mr. Psychic's House", "COPYCATS_HOUSE_1F": "Copycat's House 1F", "COPYCATS_HOUSE_2F": "Copycat's House 2F",
    "WARDENS_HOUSE": "Warden's House", "NAME_RATERS_HOUSE": "Name Rater's House", "SS_ANNE_CAPTAINS_ROOM": "Captain's Room", "VERMILION_DOCK": "Dock", "CERULEAN_MELANIES_HOUSE": "Melanie's House",
    **{f"UNDERGROUND_PATH_ROUTE_{n}": "Entrada do Underground Path" for n in (5, 6, 7, 8)}, "UNDERGROUND_PATH_NORTH_SOUTH": "North-South", "UNDERGROUND_PATH_WEST_EAST": "West-East",
    "DAYCARE": "Day Care", "SAFARI_ZONE_GATE": "Gate", "POKEMON_FAN_CLUB": "Pokémon Fan Club",
}


def resumir(obrig):
    """Os guardas da Route 23 conferem as insígnias em ordem: vale dizer quantas, e não o nome de cada uma."""
    tem = [INSIGNIAS.index(h) for h in obrig if h in INSIGNIAS]
    if len(tem) < 2:
        return obrig
    return [h for h in obrig if h not in INSIGNIAS] + [f"{max(tem) + 1} insígnias"]


# ---------------------------------------------------------------- dados
SEM_PESCA = {"MAP_ROUTE_14", "MAP_ROUTE_16", "MAP_LORELEIS_ROOM"}  # nas rotas a água fica atrás da cerca; na sala da Lorelei é enfeite
DONOS = {("VIRIDIAN_MART", "OAKS_PARCEL"): "TEXT_VIRIDIANMART_CLERK"}  # entregue por uma cena, e não por quem se fala
INALCANCAVEIS = {("SAFARI_ZONE_GATE", "NUGGET")}  # o próprio código avisa que não dá para pegar
NAO_EVOLUI = {"Yellow": {"SPECIES_PIKACHU"}}  # o Pikachu do Yellow recusa a Thunder Stone
MARCADOR_EVENTO, IMAGEM_PROPRIA = set(), set()
LUGAR_DE_OUTRA = {"CERULEAN_TRADE_HOUSE": "Cerulean City (Trade House)", "CERULEAN_MELANIES_HOUSE": "Cerulean City (Melanie's House)"}
