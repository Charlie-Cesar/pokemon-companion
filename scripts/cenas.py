"""Organiza os mapas em cenas (Hoenn, fundo do mar, cada caverna ou cidade por dentro) e descreve o caminho até cada ponto."""
import importlib
import re
from collections import defaultdict, deque
from math import sqrt

from alcance import antes
from comum import J, ler_json, titulo
from setas import setas

mundo = importlib.import_module(getattr(J, "MUNDO", "mundo"))  # o motor de Game Boy tem mapas em outro formato
Alcance, andar, layouts, mapas, script_warp, usados = mundo.Alcance, mundo.andar, mundo.layouts, mundo.mapas, mundo.script_warp, mundo.usados
LIGACOES, LIGACOES_DIVE, MARE = J.LIGACOES, J.LIGACOES_DIVE, J.MARE

secoes = getattr(mundo, "secoes", None) or {s["id"]: titulo(s.get("name", s["id"])) for s in ler_json("src/data/region_map/region_map_sections.json")["map_sections"]}
secoes |= J.SECOES


def fase_mapa(mid):
    return "evento" if J.EVENTO.search(mid) else "posgame" if J.POS_GAME.search(mid) else "historia"


def tamanho(mid):
    l = layouts[mapas[mid]["layout"]]
    return l["width"], l["height"]


def acima(mid):
    """Mapa da superfície a que um trecho subaquático pertence."""
    alvo = mapas[mid]["name"].removeprefix("Underwater_")
    return next((m for m in usados if mapas[m]["name"] in (alvo, alvo + "_Entrance", alvo + "_OuterRoom")), None) if mapas[mid]["name"].startswith("Underwater_") else None


def secao(mid):
    return mapas[acima(mid) or mid]["region_map_section"]


def nome_mapa(mid):
    if acima(mid):
        return f"{secoes[secao(mid)]} (debaixo d'água)"
    resto = nome_curto(mid)
    s = secoes[secao(mid)]
    if J.ILHAS:  # os nomes internos repetem o lugar: "FourIsland_IcefallCave_1F" já fica na seção Icefall Cave
        def limpo(t):
            return re.sub(r"[^a-z0-9]", "", t.lower())

        palavras = resto.split()
        while palavras and limpo(s).startswith(limpo(palavras[0])) and limpo(" ".join(palavras)).startswith(limpo(s)):
            for n in range(1, len(palavras) + 1):
                if limpo(" ".join(palavras[:n])) == limpo(s):
                    palavras = palavras[n:]
                    break
            else:
                break
        resto = " ".join(palavras)
        if limpo(resto).endswith(limpo(s)) or limpo(s).endswith(limpo(resto)):
            resto = ""
    return f"{s} ({resto})" if resto else s


def nome_curto(mid):
    if acima(mid):
        return "Debaixo d'água"
    if "curto" in mapas[mid]:  # o motor de Game Boy já traz o nome pronto
        return mapas[mid]["curto"]
    partes = mapas[mid]["name"].split("_", 1)
    if len(partes) == 1:
        return ""
    s = re.sub(r"(?<=[a-z])(?=[A-Z0-9])|(?<=[0-9][RF])(?=[A-Z])", " ", partes[1]).replace("_", " ")
    s = re.sub(r"\b(Steven|Birch|Brendan|May|Wally|Briney|Cozmo|Scott|Cutter|Master|Maniac|Hunter|Captain|Winstrate Family|Stern|Move Relearner|Name Rater|Champion|Drake|Glacia|Phoebe|Sidney|Lanette|Old Lady|Tunneler|Move Deleter|Friendship Rater|Wanda|Oak|Rival|Player|Warden|Lorelei|Bruno|Agatha|Lance|Psychic|Copycat)s\b", r"\1's", s)
    s = s.replace("Champions ", "Champion's ").replace("Pokemon", "Pokémon").replace(" And ", " and ").replace(" Of ", " of ").replace("Mr ", "Mr. ")
    m = re.match(r"(Low|High) Tide (.*)", s)
    return f"{m.group(2)}, maré {'baixa' if m.group(1) == 'Low' else 'alta'}" if m else s


# mapas que os vizinhos enxergam com outro tamanho: {mapa: (dx, dy, largura, altura)} do pedaço que encaixa nas bordas
POR_FORA = getattr(J, "POR_FORA", {})


def ligar(inicio, permitidos):
    """Posição relativa de mapas unidos pelas bordas."""
    def tamanho(m):
        return POR_FORA[m][2:] if m in POR_FORA else globals()["tamanho"](m)

    pos, fila = {inicio: (0, 0)}, deque([inicio])
    while fila:
        a = fila.popleft()
        (x, y), (w, h) = pos[a], tamanho(a)
        for c in mapas[a]["connections"]:
            b, o = c["map"], c["offset"]
            if c["direction"] in ("dive", "emerge") or b in pos or b not in permitidos:
                continue
            bw, bh = tamanho(b)
            pos[b] = {"up": (x + o, y - bh), "down": (x + o, y + h), "left": (x - bw, y + o), "right": (x + w, y + o)}[c["direction"]]
            fila.append(b)
    pos |= {m: (pos[m][0] - dx, pos[m][1] - dy) for m, (dx, dy, *_) in POR_FORA.items() if m in pos}
    x0, y0 = min(p[0] for p in pos.values()), min(p[1] for p in pos.values())
    return {k: (x - x0, y - y0) for k, (x, y) in pos.items()}


def caixa(pos):
    return max(x + tamanho(m)[0] for m, (x, _) in pos.items()), max(y + tamanho(m)[1] for m, (_, y) in pos.items())


def natural(mid):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", nome_curto(mid))]


externos = ligar(J.INICIO[0], set(usados))


def espalhar(blocos, vao=6):
    """Junta em fileiras pedaços que não se encostam: ({mapa: (x, y)}, largura, altura)."""
    alvo = max(max(bw for _, bw, _ in blocos), int(sqrt(sum((bw + vao) * (bh + vao) for _, bw, bh in blocos) * 1.7)))
    pos, x, y, linha, larg = {}, 0, 0, 0, 0
    for b, bw, bh in blocos:
        if x and x + bw > alvo:
            x, y, linha = 0, y + linha + vao, 0
        pos |= {m: (x + mx, y + my) for m, (mx, my) in b.items()}
        x, linha, larg = x + bw + vao, max(linha, bh), max(larg, x + bw)
    return pos, larg, y + linha


# um segundo mapa de rua, com pedaços que não se tocam
ilhas, _ilhas_w, _ilhas_h = espalhar([(b, *caixa(b)) for b in (ligar(m, set(usados)) for m in J.ILHAS[2])], 12) if J.ILHAS else ({}, 0, 0)


ruas = externos | ilhas


def montar():
    """(cenas, {mapa: (cena, x, y)})"""
    w, h = caixa(externos)
    cenas = [{"id": J.CENA, "nome": J.REGIAO, "rua": True, "visao": "_visao.png", "largura": w, "altura": h}]
    lugar = {m: (J.CENA, *p) for m, p in externos.items()}
    fundo = {m: externos[acima(m)] for m in usados if acima(m) in externos}
    if fundo:
        cenas.append({"id": "fundo", "nome": f"{J.REGIAO}, debaixo d'água", "rua": True, "largura": w, "altura": h})
    lugar |= {m: ("fundo", *p) for m, p in fundo.items()}
    if ilhas:
        cid, nome, _ = J.ILHAS
        cenas.append({"id": cid, "nome": nome, "rua": True, "visao": f"_visao_{cid}.png", "largura": _ilhas_w, "altura": _ilhas_h})
        lugar |= {m: (cid, *p) for m, p in ilhas.items()}
    grupos = defaultdict(list)
    for m in usados:
        if m not in lugar:
            grupos[secao(m)].append(m)
    com_rua = {secao(m) for m in ruas}
    for sec, ms in sorted(grupos.items(), key=lambda g: secoes[g[0]]):
        blocos, resto = [], sorted(ms, key=lambda m: (bool(nome_curto(m)), str(natural(m)[0]).startswith("Underwater"), [str(type(p)) + str(p).zfill(4) for p in natural(m)]))
        while resto:
            b = ligar(resto[0], set(ms))
            resto = [m for m in resto if m not in b]
            blocos.append((b, *caixa(b)))
        area = sum((bw + 4) * (bh + 6) for _, bw, bh in blocos)
        alvo = max(max(bw for _, bw, _ in blocos), int(sqrt(area * 1.7)))
        x = y = linha = larg = 0
        cid = re.sub(r"\W+", "_", sec.removeprefix("MAPSEC_").lower())
        for b, bw, bh in blocos:
            if x and x + bw > alvo:
                x, y, linha = 0, y + linha + 6, 0
            for m, (mx, my) in b.items():
                lugar[m] = (cid, x + mx, y + my + 3)
            x, linha, larg = x + bw + 4, max(linha, bh), max(larg, x + bw)
        cenas.append({"id": cid, "nome": secoes[sec] + (" (interiores)" if sec in com_rua else ""), "largura": larg, "altura": y + linha + 3})
    return cenas, lugar


def chegada(w):
    """[x, y] de onde a passagem deixa o jogador no outro mapa, ou None."""
    d = mapas[w["dest_map"]]
    lista = [(a["x"], a["y"]) for a in d["warp_events"]] if "dest_warp_id" in w else [a[:2] for a in d["_warps"]]
    n = int(w["dest_warp_id"]) if "dest_warp_id" in w else w["n"] - 1
    return [*lista[n]] if 0 <= n < len(lista) else None


def passagens():
    """{mapa: [{x, y, para, sai}]}; x nulo quando a ligação não é uma porta, sai nulo quando o ponto de chegada não é fixo."""
    saida = defaultdict(list)
    for mid in usados:
        vistos, (larg, alt) = [], tamanho(mid)
        for w in mapas[mid]["warp_events"]:
            d = w["dest_map"]
            if not (0 <= w["x"] < larg and 0 <= w["y"] < alt):  # sobra de desenvolvimento, ninguém chega nela
                continue
            if d not in usados or any(p["para"] == d and abs(p["x"] - w["x"]) + abs(p["y"] - w["y"]) <= 1 for p in vistos):
                continue
            vistos.append({"x": w["x"], "y": w["y"], "para": d, "sai": chegada(w)})
        saida[mid] = vistos
        for c in mapas[mid]["connections"]:
            if c["direction"] in ("dive", "emerge") and c["map"] in usados:
                saida[mid].append({"x": None, "y": None, "para": c["map"], "sai": None})
    for a, x, y, b, sai in setas(mundo):
        if a in usados and b in usados and {"x": x, "y": y, "para": b, "sai": sai} not in saida[a]:
            saida[a] = [p for p in saida[a] if p["x"] is not None or p["para"] != b] + [{"x": x, "y": y, "para": b, "sai": sai}]
    extras = [(a, b) for a, b, *_ in LIGACOES + LIGACOES_DIVE if not (J.LIGACOES_OCULTAS and J.LIGACOES_OCULTAS.search(a))] + [(a, d[0]) for a, d in mundo.dive_warp.items()] + [(a, b) for a, b in MARE.items()] + [(b, a) for a, b in MARE.items()]
    for a, b in extras:
        if a in usados and b in usados and all(p["para"] != b for p in saida[a]):
            pontos = {(x, y) for d, x, y, *_ in [*script_warp.get(a, ()), *([mundo.dive_warp[a]] if a in mundo.dive_warp else [])] if d == b}
            saida[a].append({"x": None, "y": None, "para": b, "sai": [*pontos.pop()] if len(pontos) == 1 and b not in MARE.values() else None})
    return saida


def posicao(mid, x, y):
    w, h = tamanho(mid)
    col = ("à esquerda", "", "à direita")[min(2, x * 3 // w)]
    lin = ("no alto", "", "embaixo")[min(2, y * 3 // h)]
    if w * h < 260:  # sala pequena: dizer o canto não ajuda
        return "na sala"
    if lin and col:
        return f"{lin}, {col}"
    return lin and f"{lin}, no centro" or col and f"{col}, na altura do meio" or "perto do meio"


class Caminhos:
    def __init__(self):
        self.alcance = Alcance()

    def ate(self, mid, x, y):
        obrig, ou, exato = self.alcance.precisa(mid, x, y)
        rota = self.alcance.rota(antes([*obrig, *(ou[0] if ou else [])]), mid, x if exato else None, y)
        # corta tudo antes da última vez em que se esteve na rua (ou no mar aberto)
        ult = max((i for i, m in enumerate(rota[:-1]) if m in ruas and m != mid), default=0)
        trecho = rota[ult:]
        mare = None
        if mid in COM_MARE:
            mare = "baixa" if self.mare_baixa(mid, x, y) else "alta"
            trecho = [trecho[0], mid]  # o caminho muda com a maré; o nome da sala basta
        elif mid == "MAP_ROUTE110_TRICK_HOUSE_END":
            trecho = [trecho[0], mid]  # a saída é a mesma para todos os labirintos
        elif "SHOAL_CAVE" in mid:
            trecho, mare = [trecho[0], mid], "baixa"
        if mid in ruas:
            texto = f"Fica {posicao(mid, x, y)} de {nome_mapa(mid)}."
            if len(trecho) > 1 and trecho[-2].endswith("_HARBOR"):
                texto += " Chega-se de barco, com a Seagallop Ferry."
            elif any(m not in ruas for m in trecho if m != mid) and trecho[-2] not in ruas:
                texto += " Chega-se com o barco do Mr. Briney, na Route 104." if "BRINEY" in trecho[-2] else f" Para chegar a este trecho, passe por {nome_mapa(trecho[-2])}."
        else:
            # idas e voltas entre os mesmos andares cansam: a partir de 7 passagens, só o começo e o fim
            passos, anterior = [], secao(trecho[0])
            for m in trecho[1:]:
                passos.append(nome_mapa(m) if secao(m) != anterior or len(passos) == 0 and secao(m) != secao(trecho[0]) else nome_curto(m) or nome_mapa(m))
                anterior = secao(m)
            if len(passos) > 7:
                passos = [*passos[:3], "…", *passos[-2:]]
            texto = f"Entre por {nome_mapa(trecho[0])}: {' → '.join(passos)}. Fica {posicao(mid, x, y)}."
        if mare:
            texto = re.sub(r", maré (alta|baixa)", "", texto)
        return {"precisa": J.resumir(obrig), "ou": ou, "caminho": texto, "exato": exato, **({"mare": mare} if mare else {})}

    def mare_baixa(self, mid, x, y):
        """A casa se alcança a pé com a maré baixa? Anda só dentro dos mapas de maré baixa."""
        if not hasattr(self, "_baixa"):
            guardado = {b: script_warp.pop(b, None) for b in MARE}
            self._baixa = andar([], ("MAP_SHOAL_CAVE_LOW_TIDE_ENTRANCE_ROOM", *_entrada("MAP_SHOAL_CAVE_LOW_TIDE_ENTRANCE_ROOM")))
            script_warp.update({k: v for k, v in guardado.items() if v})
        return mid in self._baixa and Alcance._perto1(self._baixa, mid, x, y)


def _entrada(mid):
    w = next(w for w in mapas[mid]["warp_events"] if w["dest_map"] == "MAP_ROUTE125")
    return w["x"], w["y"]


COM_MARE = set(MARE)
