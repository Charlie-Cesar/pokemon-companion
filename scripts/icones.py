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
OUTRO_NOME = {"ITEM_PARLYZ_HEAL": "ITEM_PARALYZE_HEAL", "ITEM_ELIXER": "ITEM_ELIXIR", "ITEM_MAX_ELIXER": "ITEM_MAX_ELIXIR", "ITEM_S_S_TICKET": "ITEM_SS_TICKET", "ITEM_EXP_ALL": "ITEM_EXP_SHARE"}


def salvar(iid, destino, tipo=None):
    """tipo: o tipo do golpe, quando o item é uma TM ou HM."""
    icone, paleta = ("TMHM", f"{tipo.capitalize()}TMHM") if tipo else _tabela[OUTRO_NOME.get(iid, iid)]
    im = Image.open(FR / (_arq[icone] + ".png"))
    pal = FR / (_pal[paleta] + ".pal")
    if pal.exists():
        cores = [tuple(map(int, l.split())) for l in pal.read_text().splitlines()[3:19]]
    else:
        p = im.getpalette()
        cores = [tuple(p[i:i + 3]) for i in range(0, 48, 3)]
    px, saida = im.load(), Image.new("RGBA", im.size)
    for y in range(im.height):
        for x in range(im.width):
            if px[x, y] & 15:
                saida.putpixel((x, y), (*cores[px[x, y] & 15], 255))
    destino.parent.mkdir(parents=True, exist_ok=True)
    saida.save(destino, optimize=True)
