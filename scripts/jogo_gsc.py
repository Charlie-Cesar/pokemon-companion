"""O que só vale para o Pokémon Gold, o Silver e o Crystal. Gold e Silver saem da mesma decompilação."""
import os
import re

JOGO = os.environ["COMPANION_JOGO"]
CRYSTAL = JOGO == "crystal"
GERACAO, MOTOR, MUNDO = 2, "gen2", "mundo_gb"
DAY_CARE = "Day Care, Route 34"
PASTA, DEFINE = "pokecrystal" if CRYSTAL else "pokegold", None
VERSAO, VERSOES, REGIAO = JOGO.capitalize(), ["Gold", "Silver", "Crystal"], "Johto"
FONTES = {"Gold": ("pokegold", "_GOLD"), "Silver": ("pokegold", "_SILVER"), "Crystal": ("pokecrystal", "_CRYSTAL")}
IMAGENS = "crystal" if CRYSTAL else "gold"  # Gold e Silver têm os mesmos mapas; o desenho dos Pokémon muda
MOSTRAR_FORA = False

# ---------------------------------------------------------------- mundo
INICIO = ("MAP_NEW_BARK_TOWN", 6, 10)
HIDEOUT, RADIO, SETE, OITO, DEZESSEIS = "Rocket Hideout resolvido", "Radio Tower resolvida", "7 insígnias", "8 insígnias", "16 insígnias"
HABILIDADES = ["Zephyr Badge", "Cut", "Bicycle", "SquirtBottle", "Fog Badge", "Rock Smash", "Surf", "Strength", HIDEOUT, "Whirlpool", SETE, "Basement Key", "Card Key", RADIO, "Clear Bell", "Waterfall", "Vencer Clair", OITO,
               "S.S. Ticket", "Machine Part", "Pass", "EXPN Card", "Rainbow Wing", DEZESSEIS]
if not CRYSTAL:
    HABILIDADES.remove("Clear Bell")
FORA = re.compile(r"BETA|MOBILE|^(TRADE_CENTER|COLOSSEUM|TIME_CAPSULE|POKECENTER_2F|SAFARI_ZONE_MAIN_OFFICE|NATIONAL_PARK_BUG_CONTEST|BATTLE_TOWER_(BATTLE_ROOM|ELEVATOR|HALLWAY))")
PRECEDE = {"Cut": ["Zephyr Badge"], "Bicycle": ["Cut"], "SquirtBottle": ["Cut"], "Rock Smash": ["SquirtBottle"], "Fog Badge": ["SquirtBottle"], "Surf": ["Fog Badge"], "Strength": ["SquirtBottle"], HIDEOUT: ["Surf"], "Whirlpool": [HIDEOUT], SETE: [HIDEOUT, "Strength"],
           "Basement Key": [SETE], "Card Key": ["Basement Key"], RADIO: ["Card Key"], "Clear Bell": [RADIO], "Waterfall": [RADIO], "Vencer Clair": [RADIO, "Strength"], OITO: ["Vencer Clair", "Whirlpool"],
           "S.S. Ticket": [OITO, "Waterfall"], "Machine Part": ["S.S. Ticket"], "Pass": ["Machine Part"], "EXPN Card": ["Machine Part"], DEZESSEIS: ["EXPN Card"],
           "Rainbow Wing": ["S.S. Ticket", "Clear Bell"] if CRYSTAL else ["EXPN Card"] if JOGO == "silver" else [RADIO]}
SO_O_MAIS_CEDO = True
IMPLICITAS = {"Zephyr Badge", "Fog Badge", "SquirtBottle", HIDEOUT, SETE, "Basement Key", "Card Key", RADIO, "Clear Bell", "Vencer Clair", OITO, "S.S. Ticket", "Machine Part", "EXPN Card"}
MARE, LIGACOES, LIGACOES_DIVE, LIGACOES_OCULTAS = {}, [], [], None
OBSTACULO = {"SPRITEMOVEDATA_SMASHABLE_ROCK": "Rock Smash", "SPRITEMOVEDATA_STRENGTH_BOULDER": "Strength", "SPRITEMOVEDATA_SUDOWOODO": "SquirtBottle"}
# {mapa: [(onde está quem não deixa passar, o que é preciso)]}
BARREIRAS = {
    "ROUTE_32": [(lambda x, y: y == 8, "Zephyr Badge")],
    "GOLDENROD_MAGNET_TRAIN_STATION": [(lambda x, y: y == 5, "Pass")], "SAFFRON_MAGNET_TRAIN_STATION": [(lambda x, y: y == 5, "Pass")],
    "OLIVINE_PORT": [(lambda x, y: (x, y) == (7, 23), "S.S. Ticket")], "VERMILION_PORT": [(lambda x, y: (x, y) == (7, 17), "S.S. Ticket")],
    "MAHOGANY_MART_1F": [(lambda x, y: (x, y) == (7, 3), "Surf")],  # Lance só abre a escada depois do Gyarados vermelho, no meio do Lake of Rage
    "MAHOGANY_TOWN": [(lambda x, y: x == 19 and y in (8, 9), RADIO), (lambda x, y: (x, y) == (6, 14), HIDEOUT)],
    "RADIO_TOWER_2F": [(lambda x, y: (x, y) == (0, 1), SETE)],
    "RADIO_TOWER_3F": [(lambda x, y: x in (14, 15) and y in (2, 3, 4, 5), "Card Key")],
    "GOLDENROD_DEPT_STORE_B1F": [(lambda x, y: x in (16, 17) and y in (4, 5), "Card Key")],
    "GOLDENROD_UNDERGROUND": [(lambda x, y: x in (18, 19) and y in (6, 7), "Basement Key")],
    "ECRUTEAK_TIN_TOWER_ENTRANCE": [(lambda x, y: y == 6 and x in (4, 5), "Clear Bell" if CRYSTAL else "Fog Badge")],
    "TIN_TOWER_1F": [(lambda x, y: (x, y) == (10, 2), "Rainbow Wing")],
    "BLACKTHORN_CITY": [(lambda x, y: (x, y) == (18, 12), RADIO), (lambda x, y: (x, y) == (20, 2), "Vencer Clair")],
    "VICTORY_ROAD_GATE": [(lambda x, y: y == 11, OITO), (lambda x, y: x == 7, DEZESSEIS), (lambda x, y: x == 12, "EXPN Card")],
    "VERMILION_CITY": [(lambda x, y: x in (34, 35) and y in (8, 9), "EXPN Card")],
    "ROUTE_5": [(lambda x, y: (x, y) == (17, 16), "Machine Part")], "ROUTE_6": [(lambda x, y: (x, y) == (17, 4), "Machine Part")],
    "ROUTE_16_GATE": [(lambda x, y: x == 5, "Bicycle")], "ROUTE_17_ROUTE_18_GATE": [(lambda x, y: x == 5, "Bicycle")],
    # a lava de Cinnabar fecha a Route 19 até alguém chegar à Route 20 pelo outro lado
    "ROUTE_19": [(lambda x, y: (x // 2 * 2, y // 2 * 2) in ((6, 6), (8, 6), (10, 6), (12, 8), (4, 8), (10, 10)), "nunca")],
}
VIAGENS = [("OLIVINE_PORT", "FAST_SHIP_1F", 25, 1, "S.S. Ticket"), ("VERMILION_PORT", "FAST_SHIP_1F", 25, 1, "S.S. Ticket"), ("FAST_SHIP_1F", "VERMILION_PORT", 7, 17), ("FAST_SHIP_1F", "OLIVINE_PORT", 7, 23),
           ("GOLDENROD_MAGNET_TRAIN_STATION", "SAFFRON_MAGNET_TRAIN_STATION", 11, 6, "Pass"), ("SAFFRON_MAGNET_TRAIN_STATION", "GOLDENROD_MAGNET_TRAIN_STATION", 11, 6, "Pass"), ("LANCES_ROOM", "HALL_OF_FAME", 4, 13)]

# ---------------------------------------------------------------- cenas
CENA, ILHAS, SECOES = "johto", ("kanto", "Kanto", ["MAP_PALLET_TOWN", "MAP_ROUTE_28", "MAP_ROUTE_23"]), {}
EVENTO = re.compile(r"^$")
POS_GAME = re.compile(r"^MAP_(PALLET|REDS_|BLUES_|OAKS_|VIRIDIAN|TRAINER_HOUSE|PEWTER|MOUNT_MOON|CERULEAN|VERMILION|POKEMON_FAN_CLUB|SAFFRON|FIGHTING_DOJO|MR_PSYCHICS|SILPH|COPYCATS|CELADON|LAVENDER|MR_FUJIS|SOUL_HOUSE|LAV_RADIO|"
                      r"FUCHSIA|SAFARI|BILLS_(HOUSE|OLDER)|CINNABAR|SEAFOAM|POWER_PLANT|ROCK_TUNNEL|DIGLETTS|UNDERGROUND_PATH|FAST_SHIP|SILVER_CAVE|ROUTE_(\d|1\d|2[0-2]|24|25|28)(_|$)" + (r"|TIN_TOWER_([2-9]F|ROOF)" if JOGO != "gold" else "") + ")")
HAB_POSGAME = {"S.S. Ticket", "Pass", "Machine Part", "EXPN Card", DEZESSEIS} | ({"Rainbow Wing"} if JOGO != "gold" else set()) | ({"Silver Wing"} if JOGO != "silver" else set())
ITENS_EVENTO, TARDE = set(), re.compile(r"^NPC_(ELMS_LAB_S_S_TICKET" + (r"|ROUTE_30_HP_UP|ROUTE_44_CARBOS|ROUTE_45_IRON|ROUTE_46_CALCIUM|OLIVINE_LIGHTHOUSE_2F_PROTEIN|TIN_TOWER_1F_RAINBOW_WING" if CRYSTAL else "") + ")$")
EXIGE_MARCADOR = {"NPC_WHIRL_ISLAND_LUGIA_CHAMBER_LUGIA": ["Silver Wing"], "NPC_TIN_TOWER_ROOF_HO_OH": ["Rainbow Wing"], "NPC_VERMILION_CITY_SNORLAX": ["EXPN Card"]}
MARCADOR_EVENTO = {"NPC_ILEX_FOREST_CELEBI", "NPC_GOLDENROD_POKECENTER_1F_GS_BALL", "NPC_AZALEA_TOWN_GS_BALL", "NPC_GOLDENROD_POKECENTER_1F_REVIVE", "NPC_GOLDENROD_POKECENTER_1F_EON_MAIL"}
IMAGEM_PROPRIA, NAO_EVOLUI, SEM_PESCA, INALCANCAVEIS = set(), {}, set(), set()
LUGAR_DE_OUTRA = {"DRAGON_SHRINE": "Dragon's Den"}
DE_ANTES = ["red", "blue", "yellow"]  # jogos que trocam com estes pela Time Capsule
DONOS = {("TIN_TOWER_1F", "SUICUNE"): "TINTOWER1F_SUICUNE", ("MR_POKEMONS_HOUSE", "MYSTERY_EGG"): "MRPOKEMONSHOUSE_GENTLEMAN"}
LUGAR = {"MT_MOON": "Mt. Moon", "MT_MORTAR": "Mt. Mortar", "LAV_RADIO_TOWER": "Lavender Radio Tower", "FAST_SHIP": "S.S. Aqua", "DIGLETTS_CAVE": "Diglett's Cave", "LIGHTHOUSE": "Olivine Lighthouse", "UNDERGROUND_PATH": "Underground Path",
         "DRAGONS_DEN": "Dragon's Den", "INDIGO_PLATEAU": "Indigo Plateau", "WHIRL_ISLANDS": "Whirl Islands", "RUINS_OF_ALPH": "Ruins of Alph", "LAKE_OF_RAGE": "Lake of Rage"}
SECAO, CURTO = {}, {}
TROCA_NOME = [(r"\bMr (?=[A-Z])", "Mr. "), (r"\bBills Older Sisters\b", "Bill's Older Sister's"),
              (r"\b(Kurt|Emy|Kyle|Tim|Bill|Red|Blue|Oak|Elm|Player|Neighbor|Trio|Mania|Family|Fuji|Psychic|Copycat|Pokémon|Karen|Koga|Will|Bruno|Lance|Diglett|Captain|Warden|Gent|Earl|Seer|Move Deleter|Diglett)s (?=[A-Z])", r"\1's "),
              (r"\bLav Radio Tower 1F", "1F"), (r"^Mount (Mortar|Moon) ", ""), (r"^Fast Ship ", ""), (r"^Island (?=(B\dF|Cave|Lugia))", ""), (r"\bHo Oh\b", "Ho-Oh"),
              (r"PPSpeech", "PP Speech"), (r"\bPoke Seer", "Poké Seer"), (r"\bOf\b", "of"), (r"^Day of", "Day of"), (r"^(Mount Moon)$", "Caverna")]


def resumir(obrig):
    return obrig
