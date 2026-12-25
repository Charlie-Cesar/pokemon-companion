"""Ícones de itens do FireRed, usados pelos jogos de Game Boy, que não têm desenho nenhum para itens."""
import re

from PIL import Image

from comum import FONTE, ler

FR = FONTE / "pokefirered"


def _ler(rel):
    return ler(rel, FR)


_tabela = {a: (b, c) for a, b, c in re.findall(r"\[(ITEM_\w+)\]\s*=\s*\{gItemIcon_(\w+), gItemIconPalette_(\w+)\}", _ler("src/data/item_icon_table.h"))}
_arq = dict(re.findall(r'gItemIcon_(\w+)\[\]\s*=\s*INC\w+\("(graphics/items/icons/\w+)\.', _ler("src/data/graphics/items.h")))
_pal = dict(re.findall(r'gItemIconPalette_(\w+)\[\]\s*=\s*INC\w+\("(graphics/items/[\w/]+)\.', _ler("src/data/graphics/items.h")))
OUTRO_NOME = {"ITEM_PARLYZ_HEAL": "ITEM_PARALYZE_HEAL", "ITEM_ELIXER": "ITEM_ELIXIR", "ITEM_MAX_ELIXER": "ITEM_MAX_ELIXIR", "ITEM_S_S_TICKET": "ITEM_SS_TICKET", "ITEM_EXP_ALL": "ITEM_EXP_SHARE",
              # as berries da segunda geração viraram estas, com o mesmo efeito
              "ITEM_BERRY": "ITEM_ORAN_BERRY", "ITEM_GOLD_BERRY": "ITEM_SITRUS_BERRY", "ITEM_PSNCUREBERRY": "ITEM_PECHA_BERRY", "ITEM_PRZCUREBERRY": "ITEM_CHERI_BERRY", "ITEM_BURNT_BERRY": "ITEM_ASPEAR_BERRY",
              "ITEM_ICE_BERRY": "ITEM_RAWST_BERRY", "ITEM_BITTER_BERRY": "ITEM_PERSIM_BERRY", "ITEM_MINT_BERRY": "ITEM_CHESTO_BERRY", "ITEM_MIRACLEBERRY": "ITEM_LUM_BERRY", "ITEM_MYSTERYBERRY": "ITEM_LEPPA_BERRY",
              "ITEM_BLACKBELT_I": "ITEM_BLACK_BELT", "ITEM_BLACKGLASSES": "ITEM_BLACK_GLASSES", "ITEM_ENERGYPOWDER": "ITEM_ENERGY_POWDER", "ITEM_NEVERMELTICE": "ITEM_NEVER_MELT_ICE", "ITEM_SILVERPOWDER": "ITEM_SILVER_POWDER",
              "ITEM_THUNDERSTONE": "ITEM_THUNDER_STONE", "ITEM_TINYMUSHROOM": "ITEM_TINY_MUSHROOM", "ITEM_PINK_BOW": "ITEM_SILK_SCARF", "ITEM_RAGECANDYBAR": "ITEM_LAVA_COOKIE", "ITEM_SECRETPOTION": "ITEM_SUPER_POTION",
              "ITEM_EON_MAIL": "ITEM_DREAM_MAIL", "ITEM_PASS": "ITEM_RAINBOW_PASS", "ITEM_LOST_ITEM": "ITEM_POKE_DOLL", "ITEM_MACHINE_PART": "ITEM_METAL_COAT", "ITEM_CLEAR_BELL": "ITEM_SOOTHE_BELL",
              "ITEM_SQUIRTBOTTLE": "ITEM_WAILMER_PAIL", "ITEM_MYSTERY_EGG": "ITEM_LUCKY_EGG", "ITEM_BERSERK_GENE": "ITEM_UP_GRADE"}
# o que não tem parente no FireRed: (desenho parecido, cor)
TINGIDO = {"ITEM_RED_APRICORN": ("ITEM_ORAN_BERRY", (214, 60, 48)), "ITEM_BLU_APRICORN": ("ITEM_ORAN_BERRY", (72, 104, 216)), "ITEM_YLW_APRICORN": ("ITEM_ORAN_BERRY", (232, 192, 48)), "ITEM_GRN_APRICORN": ("ITEM_ORAN_BERRY", (80, 168, 72)),
           "ITEM_WHT_APRICORN": ("ITEM_ORAN_BERRY", (232, 232, 224)), "ITEM_BLK_APRICORN": ("ITEM_ORAN_BERRY", (88, 88, 96)), "ITEM_PNK_APRICORN": ("ITEM_ORAN_BERRY", (236, 136, 176)),
           "ITEM_LEVEL_BALL": ("ITEM_POKE_BALL", (216, 152, 40)), "ITEM_LURE_BALL": ("ITEM_POKE_BALL", (56, 128, 208)), "ITEM_MOON_BALL": ("ITEM_POKE_BALL", (72, 88, 128)), "ITEM_FRIEND_BALL": ("ITEM_POKE_BALL", (88, 168, 64)),
           "ITEM_FAST_BALL": ("ITEM_POKE_BALL", (240, 168, 64)), "ITEM_HEAVY_BALL": ("ITEM_POKE_BALL", (128, 136, 152)), "ITEM_LOVE_BALL": ("ITEM_POKE_BALL", (232, 120, 176)), "ITEM_GS_BALL": ("ITEM_POKE_BALL", (216, 184, 72)),
           "ITEM_BLUE_CARD": ("ITEM_CARD_KEY", (72, 120, 224)), "ITEM_RED_SCALE": ("ITEM_DRAGON_SCALE", (216, 56, 48)), "ITEM_RAINBOW_WING": ("ITEM_SHARP_BEAK", (240, 144, 64)), "ITEM_SILVER_WING": ("ITEM_SHARP_BEAK", (168, 184, 216))}


def _tingir(cor, nova):
    """Troca a cor das partes coloridas e guarda claro e escuro."""
    if max(cor) - min(cor) < 40:
        return cor
    return tuple(min(255, int(c * (max(cor) + min(cor)) / 2 / 128)) for c in nova)


def salvar(iid, destino, tipo=None):
    """tipo: o tipo do golpe, quando o item é uma TM ou HM."""
    icone, paleta = ("TMHM", f"{tipo.capitalize()}TMHM") if tipo else _tabela[TINGIDO[iid][0] if iid in TINGIDO else OUTRO_NOME.get(iid, iid)]
    im = Image.open(FR / (_arq[icone] + ".png"))
    pal = FR / (_pal[paleta] + ".pal")
    if pal.exists():
        cores = [tuple(map(int, l.split())) for l in pal.read_text().splitlines()[3:19]]
    else:
        p = im.getpalette()
        cores = [tuple(p[i:i + 3]) for i in range(0, 48, 3)]
    if iid in TINGIDO:
        cores = [_tingir(c, TINGIDO[iid][1]) for c in cores]
    px, saida = im.load(), Image.new("RGBA", im.size)
    for y in range(im.height):
        for x in range(im.width):
            if px[x, y] & 15:
                saida.putpixel((x, y), (*cores[px[x, y] & 15], 255))
    destino.parent.mkdir(parents=True, exist_ok=True)
    saida.save(destino, optimize=True)
