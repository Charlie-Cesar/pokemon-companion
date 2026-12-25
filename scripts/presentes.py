"""Itens entregues por personagens e Pokémon fixos: de quem vêm e em que casa do mapa estão."""
from collections import defaultdict

from comum import J
from eventos import entregas
from mundo import mapas, usados


def donos():
    """{(mapa, alvo): [{x, y, rotulos, comando, valor}]}"""
    achados = defaultdict(list)
    for mid in usados:
        m = mapas[mid]
        eventos = [(0, o) for o in m["object_events"]] + [(1, b) for b in m["bg_events"] if b["type"] == "sign"] + [(2, c) for c in m["coord_events"]]
        for ordem, o in eventos:
            s = o.get("script", "0x0")
            if s in ("0x0", "NULL") or "ITEM_BALL" in o.get("graphics_id", "") and "Item" in s:
                continue
            for r, i, cmd, alvo, valor in entregas(s):
                if J.IGNORAR.search(r) or not alvo.startswith(("ITEM_", "SPECIES_", "SORTEIO")):
                    continue
                achados[mid, alvo].append({"x": o["x"], "y": o["y"], "ordem": ordem, "rotulo": r, "linha": i, "cmd": cmd, "valor": valor, "script": s,
                                           "local": o.get("local_id"), "gfx": o.get("graphics_id", ""), "flag": o.get("flag")})
    return achados


if __name__ == "__main__":
    for (mid, alvo), l in donos().items():
        print(mid[4:], alvo, " | ".join(sorted({f"{d['x']},{d['y']} {'OBC'[d['ordem']]} {d['rotulo'].split('EventScript_')[-1]}:{d['linha']} {d['cmd'][:7]} {d['valor'] or ''}" for d in l})))
