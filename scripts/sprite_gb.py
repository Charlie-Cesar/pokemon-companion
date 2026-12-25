"""Recorta o desenho de um Pokémon de Game Boy: fundo transparente, quadro de 64x64 e ícone pequeno."""
from PIL import Image, ImageDraw


def quadro(im, cores):
    """im: imagem com os tons 0 a 3. O branco de fora vira transparente; o de dentro do desenho fica."""
    fundo = Image.new("L", (im.width + 2, im.height + 2), 0)
    fundo.paste(im, (1, 1))
    ImageDraw.floodfill(fundo, (0, 0), 9)
    saida = Image.new("RGBA", (64, 64))
    for y in range(im.height):
        for x in range(im.width):
            c = fundo.getpixel((x + 1, y + 1))
            if c != 9:
                saida.putpixel((x + (64 - im.width) // 2, y + 60 - im.height), (*cores[c], 255))
    return saida


def salvar(normal, nome, img, shiny=None):
    (img / "pokemon").mkdir(parents=True, exist_ok=True)
    (img / "icones").mkdir(parents=True, exist_ok=True)
    normal.save(img / "pokemon" / f"{nome}_normal.png", optimize=True)
    if shiny:
        shiny.save(img / "pokemon" / f"{nome}_shiny.png", optimize=True)
    caixa = normal.getbbox()
    lado = max(caixa[2] - caixa[0], caixa[3] - caixa[1])
    recorte = Image.new("RGBA", (lado, lado))
    recorte.paste(normal.crop(caixa), ((lado - caixa[2] + caixa[0]) // 2, lado - caixa[3] + caixa[1]))
    recorte.resize((32, 32), Image.Resampling.LANCZOS).save(img / "icones" / f"{nome}.png", optimize=True)
