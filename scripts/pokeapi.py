"""PokéAPI com cópia em disco: cada endereço é baixado uma vez só."""
import json
import urllib.error
import urllib.request

from comum import FONTE, gravar

CACHE = FONTE / "pokeapi"
RENOMEADOS = {"faint-attack": "feint-attack", "smelling-salt": "smelling-salts", "hi-jump-kick": "high-jump-kick", "softboiled": "soft-boiled", "selfdestruct": "self-destruct",
              "conversion2": "conversion-2", "psychic-m": "psychic", "bubblebeam": "bubble-beam", "thundershock": "thunder-shock", "thunderpunch": "thunder-punch", "dynamicpunch": "dynamic-punch",
              "dragonbreath": "dragon-breath", "extremespeed": "extreme-speed", "ancientpower": "ancient-power", "sonicboom": "sonic-boom", "poisonpowder": "poison-powder",
              "doubleslap": "double-slap", "solarbeam": "solar-beam", "vicegrip": "vice-grip", "smokescreen": "smokescreen"}


def api(rota):
    arq = CACHE / (rota.strip("/").replace("/", "_") + ".json")
    if not arq.exists():
        req = urllib.request.Request(f"https://pokeapi.co/api/v2/{rota}", headers={"User-Agent": "personal-offline-tool/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                gravar(arq, json.load(r))
        except urllib.error.HTTPError as erro:
            if erro.code != 404:
                raise
            return None
    return json.loads(arq.read_text(encoding="utf8"))


def slug(s):
    s = s.lower().replace("_", "-").removeprefix("move-").removeprefix("item-")
    return RENOMEADOS.get(s, s)
