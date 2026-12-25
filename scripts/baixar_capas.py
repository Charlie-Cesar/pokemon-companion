"""Baixa as capas americanas do Bulbagarden Archives (uma vez só) e gera dados/jogos.json."""
import io
import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

from comum import DADOS, gravar

GRUPOS = [
    ("Red / Blue / Yellow", 1, ["Red", "Blue", "Yellow"]), ("Gold / Silver / Crystal", 2, ["Gold", "Silver", "Crystal"]),
    ("Ruby / Sapphire / Emerald", 3, ["Ruby", "Sapphire", "Emerald"]), ("FireRed / LeafGreen", 3, ["FireRed", "LeafGreen"]),
    ("Diamond / Pearl / Platinum", 4, ["Diamond", "Pearl", "Platinum"]), ("HeartGold / SoulSilver", 4, ["HeartGold", "SoulSilver"]),
    ("Black / White", 5, ["Black", "White"]), ("Black 2 / White 2", 5, ["Black 2", "White 2"]), ("X / Y", 6, ["X", "Y"]),
    ("Omega Ruby / Alpha Sapphire", 6, ["Omega Ruby", "Alpha Sapphire"]), ("Sun / Moon", 7, ["Sun", "Moon"]),
    ("Ultra Sun / Ultra Moon", 7, ["Ultra Sun", "Ultra Moon"]), ("Let's Go", 7, ["Let's Go, Pikachu!", "Let's Go, Eevee!"]),
    ("Sword / Shield", 8, ["Sword", "Shield"]), ("Brilliant Diamond / Shining Pearl", 8, ["Brilliant Diamond", "Shining Pearl"]),
    ("Legends: Arceus", 8, ["Legends: Arceus"]), ("Scarlet / Violet", 9, ["Scarlet", "Violet"]), ("Legends: Z-A", 9, ["Legends: Z-A"]),
]
JPG = {"Emerald", "Diamond", "Pearl", "HeartGold", "SoulSilver"}
UA = {"User-Agent": "personal-offline-tool/1.0"}


def slug(n):
    return "".join(c if c.isalnum() else "-" for c in n.lower().replace("'", "")).strip("-").replace("--", "-")


def arquivo(n):
    limpo = n.replace("'", "").replace(",", "").replace("!", "").replace(":", "")
    return f"File:{limpo} EN boxart.{'jpg' if n in JPG else 'png'}"


def abrir(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return r.read()


JOGOS = DADOS / "jogos.json"  # quem já está pronto continua pronto
PRONTOS = {j["id"] for g in json.loads(JOGOS.read_text(encoding="utf8")) for j in g["jogos"] if j["pronto"]} if JOGOS.exists() else set()
pasta = DADOS / "capas"
pasta.mkdir(parents=True, exist_ok=True)
nomes = [n for _, _, js in GRUPOS for n in js]
faltam = [n for n in nomes if not (pasta / f"{slug(n)}.webp").exists()]
if faltam:
    q = urllib.parse.urlencode({"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url", "titles": "|".join(map(arquivo, faltam))})
    paginas = json.loads(abrir("https://archives.bulbagarden.net/w/api.php?" + q))["query"]["pages"].values()
    urls = {p["title"]: p["imageinfo"][0]["url"] for p in paginas if "imageinfo" in p}

    def baixar(n):
        if arquivo(n) not in urls:
            return f"SEM CAPA: {n}"
        im = Image.open(io.BytesIO(abrir(urls[arquivo(n)]))).convert("RGB")
        im.thumbnail((420, 420))
        im.save(pasta / f"{slug(n)}.webp", quality=88)
        time.sleep(0.3)

    with ThreadPoolExecutor(3) as ex:
        for erro in filter(None, ex.map(baixar, faltam)):
            print(erro)
cores = {j["id"]: {k: j[k] for k in ("cor", "fundo") if k in j} for g in json.loads(JOGOS.read_text("utf-8")) for j in g["jogos"]} if JOGOS.exists() else {}
gravar(DADOS / "jogos.json", [{"grupo": g, "geracao": ger, "jogos": [
    {"id": slug(n), "nome": f"Pokémon {n}", "capa": f"{slug(n)}.webp" if (pasta / f"{slug(n)}.webp").exists() else None,
     "pronto": slug(n) in PRONTOS, **cores.get(slug(n), {})} for n in js]} for g, ger, js in GRUPOS])
print(len(nomes), "jogos,", len(list(pasta.glob("*.webp"))), "capas")
