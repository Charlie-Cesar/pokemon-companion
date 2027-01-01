"""Contagens dos jogos da primeira geração, lidas direto da decompilação, sem usar o extrator."""
import re
from collections import Counter, defaultdict

from comum import BASE, JOGO


def ler(rel):
    """Só o que vale para esta versão: IF DEF(_RED) … ENDC."""
    saida, vale = [], True
    for l in (BASE / rel).read_text(encoding="utf8").splitlines():
        if m := re.match(r"\s*IF DEF\(_(\w+)\)", l):
            vale = m[1] == JOGO.upper()
        elif re.match(r"\s*ELSE", l):
            vale = not vale
        elif re.match(r"\s*ENDC", l):
            vale = True
        elif vale:
            saida.append(l.split(";")[0].rstrip())
    return "\n".join(saida)


def contagens(mapas, porId, itens, conferir):
    arquivo = {}  # mapa -> nome do arquivo dele
    for c in (BASE / "data/maps/headers").glob("*.asm"):
        if m := re.search(r"map_header (\w+), (\w+)", c.read_text(encoding="utf8")):
            arquivo["MAP_" + m[2]] = m[1]
    ids_mapas = {m["id"] for m in mapas["mapas"]}
    escondidos = Counter("MAP_" + x for x in re.findall(r"^\s*hidden_item (\w+),\s*\d+,\s*\d+(?!.*(?:inaccessible|unused))", (BASE / "data/events/hidden_item_coords.asm").read_text(encoding="utf8"), re.M | re.I))  # o próprio código marca os que não dá para pegar
    rotulos = re.findall(r"^\s*dw (\w+)", ler("data/wild/grass_water.asm").split("WildDataPointers:")[1], re.M)
    constantes = re.findall(r"^\s*map_const (\w+),", ler("constants/map_constants.asm"), re.M)
    selvagens = {}
    for c in (BASE / "data/wild/maps").glob("*.asm"):
        t = ler(f"data/wild/maps/{c.name}")
        for nome, corpo in re.findall(r"^(\w+):\n(.*?end_water_wildmons)", t, re.M | re.S):
            g, a = corpo.split("end_grass_wildmons")
            selvagens[nome] = [[(int(n), e) for n, e in re.findall(r"db\s+(\d+),\s*(\w+)", x)] for x in (g, a)]
    todos = [k for m in mapas["mapas"] for k in m["marcadores"]]
    conferir(len({k["id"] for k in todos}) == len(todos), "marcador com id repetido")
    achados = Counter()
    for m in mapas["mapas"]:
        mid, k = m["id"], m["marcadores"]
        t = ler(f"data/maps/objects/{arquivo[mid]}.asm") if mid in arquivo else ""
        objs = [[a.strip() for a in l.split(",")] for l in re.findall(r"^\s*object_event (.+)$", t, re.M)]
        bolas = [o for o in objs if len(o) == 7 and o[6] not in ("0",)]
        lutas = [o for o in objs if len(o) == 8 and not o[6].startswith("OPP_")]
        conferir(sum(x["id"].startswith("BOLA_") for x in k) == len(bolas), f"{mid}: itens visíveis {len(bolas)}")
        conferir(sum(x["tipo"] == "escondido" for x in k) == escondidos[mid], f"{mid}: escondidos")
        for o in lutas:
            conferir(any(x.get("especie") == "SPECIES_" + o[6] and (x["x"], x["y"]) == (int(o[0]), int(o[1])) for x in k), f"{mid}: falta {o[6]}")
        achados.update(bolas=len(bolas), lutas=len(lutas))
        pontos = {(int(a), int(b)) for a, b in re.findall(r"^\s*(?:object|bg|warp)_event\s+(\d+),\s*(\d+)", t, re.M)}
        for x in k:
            if not x["id"].startswith("ESCONDIDO_"):
                conferir((x["x"], x["y"]) in pontos or x["item" if "item" in x else "especie"] is None or "PRIZE_ROOM" in x["id"], f"{x['id']}: posição não bate com nenhum evento do mapa")
            conferir(bool(x["caminho"]) or x["id"].startswith("NPC_"), f"{x['id']}: sem caminho")
            conferir(x["especie"] in porId if x.get("especie") else x["item"] in itens, f"{x['id']}: sem ficha")
        for w in m["passagens"]:
            conferir(w["para"] in ids_mapas, f"{mid}: passagem para fora")
            a = next(a for a in mapas["mapas"] if a["id"] == w["para"])
            conferir(w["sai"] is None or 0 <= w["sai"][0] < a["w"] and 0 <= w["sai"][1] < a["h"], f"{mid}: chegada fora do mapa")
        i = constantes.index(mid[4:]) if mid[4:] in constantes else None
        for metodo, lista in zip(("Grama", "Surf"), selvagens.get(rotulos[i], [[], []]) if i is not None and i < len(rotulos) else [[], []]):
            nossos = [r for r in m["encontros"] if (r["metodo"] == "Surf") == (metodo == "Surf") and r["metodo"] in ("Grama", "Andando", "Surf")]
            deles = defaultdict(list)
            for n, e in lista:
                deles["SPECIES_" + e].append(n)
            conferir({r["especie"]: (r["min"], r["max"]) for r in nossos} == {e: (min(v), max(v)) for e, v in deles.items()}, f"{mid}: {metodo} {nossos} x {dict(deles)}")
            conferir(not lista or abs(sum(r["chance"] for r in nossos) - 100) < 0.6, f"{mid}: as chances de {metodo} não somam 100%")
    print("no código:", dict(achados), "escondidos", sum(escondidos.values()), "| mapas:", len(ids_mapas), "| fora do app:", sorted("MAP_" + c for c in constantes if "MAP_" + c not in ids_mapas and "UNUSED" not in c))
    conferir(not {m for m in set(escondidos) - ids_mapas if "UNUSED" not in m}, "item escondido em mapa que ficou de fora")
