"""Contagens dos jogos da segunda geração, lidas direto da decompilação, sem usar o extrator."""
import re
from collections import Counter, defaultdict

from comum import BASE, JOGO


def ler(rel):
    """Só o que vale para esta versão: IF DEF(_GOLD) … ENDC."""
    saida, vale = [], True
    for l in (BASE / rel).read_text(encoding="utf8").splitlines():
        if m := re.match(r"\s*(?:IF|ELIF) DEF\(_(\w+)\)", l, re.I):
            vale = m[1] == JOGO.upper()
        elif re.match(r"\s*ELSE", l, re.I):
            vale = not vale
        elif re.match(r"\s*ENDC", l, re.I):
            vale = True
        elif vale:
            saida.append(l.split(";")[0].rstrip())
    return "\n".join(saida)


def contagens(mapas, porId, itens, conferir):
    nomes = re.findall(r"^\s*map_attributes (\w+), (\w+),", ler("data/maps/attributes.asm"), re.M)
    arquivo = {"MAP_" + c: n for n, c in nomes}
    especies = lambda c: "SPECIES_" + {"MR__MIME": "MR_MIME", "FARFETCH_D": "FARFETCHD"}.get(c, c)
    ids = {m["id"] for m in mapas["mapas"]}
    selvagens = defaultdict(lambda: [set(), set(), set()])
    agua = {}
    for regiao in ("johto", "kanto"):
        for mapa, corpo in re.findall(r"def_grass_wildmons (\w+)\n(.*?)end_grass_wildmons", ler(f"data/wild/{regiao}_grass.asm"), re.S):
            l = [(int(n), especies(e)) for n, e in re.findall(r"db +(\d+), +(\w+)\s*$", corpo, re.M)]
            conferir(len(l) == 21, f"{mapa}: tabela de grama com {len(l)} vagas")
            selvagens["MAP_" + mapa] = l
        for mapa, corpo in re.findall(r"def_water_wildmons (\w+)\n(.*?)end_water_wildmons", ler(f"data/wild/{regiao}_water.asm"), re.S):
            agua["MAP_" + mapa] = [(int(n), especies(e)) for n, e in re.findall(r"db +(\d+), +(\w+)\s*$", corpo, re.M)]
    achados = Counter()
    for m in mapas["mapas"]:
        mid, k = m["id"], m["marcadores"]
        t = re.sub(r"^Unused\w+:.*?(?=^\w+:)", "", ler(f"maps/{arquivo[mid]}.asm"), flags=re.M | re.S)  # sem os scripts que o jogo não usa
        objs = [[a.strip() for a in l.split(",")] for l in re.findall(r"^\s*object_event (.+)$", t, re.M)]
        bolas = [o for o in objs if o[9] == "OBJECTTYPE_ITEMBALL"]
        frutas = re.findall(r"^\s*fruittree (\w+)", t, re.M)
        escondidos = re.findall(r"^\s*bg_event +\d+, +\d+, BGEVENT_ITEM", t, re.M)
        conferir(sum(x["id"].startswith("BOLA_") for x in k) == len(bolas), f"{mid}: itens visíveis {len(bolas)}")
        conferir(sum(x["id"].startswith("FRUTA_") for x in k) == len(frutas), f"{mid}: árvores de fruta {len(frutas)}")
        conferir(sum(x["tipo"] == "escondido" for x in k) == len(escondidos), f"{mid}: escondidos {len(escondidos)}")
        dados = set(re.findall(r"^\s*(?:verbosegiveitemvar|verbosegiveitem|giveitem) (\w+)", t, re.M)) - {"ITEM_FROM_MEM", "FRESH_WATER", "SODA_POP", "LEMONADE"}
        fixos = {especies(e) for e in re.findall(r"^\s*(?:givepoke|giveegg|loadwildmon) (\w+)", t, re.M)}
        meus = {x["item"][5:] for x in k if x["id"].startswith("NPC_") and "item" in x}
        versao_dupla = "checkver" in t  # nestes mapas cada versão usa só uma parte do script
        conferir(meus == dados or versao_dupla and meus < dados, f"{mid}: presentes só aqui {meus - dados}, só no código {dados - meus}")
        falta = fixos - {x.get("especie") for x in k}
        conferir(not falta or versao_dupla or mid == "MAP_ROUTE_29", f"{mid}: falta {falta}")
        achados.update(bolas=len(bolas), frutas=len(frutas), escondidos=len(escondidos), presentes=len(dados), fixos=len(fixos))
        if versao_dupla:
            print("  duas versões no mesmo script:", mid[4:], "fora desta:", sorted(dados - meus), sorted(falta))
        pontos = {(int(a), int(b)) for a, b in re.findall(r"^\s*(?:object|bg|warp|coord)_event\s+(\d+),\s*(\d+)", t, re.M)}
        for x in k:
            conferir((x["x"], x["y"]) in pontos, f"{x['id']}: posição não bate com nenhum evento do mapa")
            conferir(bool(x["caminho"]) or x["id"].startswith("NPC_"), f"{x['id']}: sem caminho")
            conferir(x["especie"] in porId if x.get("especie") else x["item"] in itens, f"{x['id']}: sem ficha")
        for w in m["passagens"]:
            conferir(w["para"] in ids, f"{mid}: passagem para fora")
            a = next(a for a in mapas["mapas"] if a["id"] == w["para"])
            conferir(w["sai"] is None or 0 <= w["sai"][0] < a["w"] and 0 <= w["sai"][1] < a["h"], f"{mid}: chegada fora do mapa")
        for metodos, lista, extra in ((("Grama", "Andando"), selvagens.get(mid, []), 0), (("Surf",), agua.get(mid, []), 4)):
            nossos = [r for r in m["encontros"] if r["metodo"] in metodos]
            niveis = defaultdict(list)
            for n, e in lista:
                niveis[e] += [n, n + extra]
            conferir({r["especie"]: (r["min"], r["max"]) for r in nossos} == {e: (min(v), max(v)) for e, v in niveis.items()}, f"{mid}: {metodos} não bate com o código")
    print("no código:", dict(achados), "| mapas:", len(ids), "| fora do app:", sorted(i[4:] for i in arquivo if i not in ids))
    sobra = (set(selvagens) | set(agua)) - ids
    conferir(not sobra, f"mapas com Pokémon que ficaram de fora: {sobra}")
