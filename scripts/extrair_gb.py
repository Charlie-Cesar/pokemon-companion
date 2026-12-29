"""Gera dados/<jogo> para os jogos de Game Boy e Game Boy Color. Pode ser rodado de novo a qualquer momento.

Uso: python extrair_gb.py red | blue | yellow | gold | silver | crystal [--so-dados]
"""
import importlib
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from PIL import Image

from cenas import Caminhos, externos, fase_mapa, ilhas, montar, nome_curto, nome_mapa, passagens, tamanho
from traduzir import traduzir
from comum import DADOS, JOGO, J, gravar

D = importlib.import_module(f"dados_{J.MOTOR}")
G = importlib.import_module(J.MOTOR)
SAIDA, IMG = DADOS / JOGO, DADOS / J.IMAGENS / "img"
SO_DADOS = "--so-dados" in sys.argv  # reaproveita os mapas já desenhados
FASES = ["historia", "posgame", "evento", "troca"]
mapas, usados = G.mapas, G.usados
TROCA = D.EVOLUI_POR_TROCA


def marcadores(caminhos):
    saida = {}
    for mid in usados:
        saida[mid] = []
        for ident, x, y, alvo, forma, nivel in D.marcadores(mid):
            assert len(ident) <= 80 and all(k["id"] != ident for k in saida[mid]), ident
            achado = caminhos.ate(mid, x, y)
            achado["precisa"] = [*dict.fromkeys([*J.EXIGE_MARCADOR.get(ident, []), *achado["precisa"]])]
            if forma:
                resto = {"tipo": "fixo", "especie": f"SPECIES_{alvo}", "forma": forma, "nivel": nivel}
            else:
                tipo = "escondido" if ident.startswith("ESCONDIDO_") else "tm" if re.match(r"[TH]M_", alvo) else D.tipo_item(ident, alvo)
                resto = {"tipo": tipo, "item": f"ITEM_{alvo}"}
            saida[mid].append({"id": ident, "x": x, "y": y, **resto, **achado})
    return saida


def fase_marcador(k):
    """Quando a fase do marcador é diferente da do lugar em que ele está."""
    if k.get("item") in J.ITENS_EVENTO or k["id"] in J.MARCADOR_EVENTO:
        return "evento"
    return "posgame" if J.TARDE.search(k["id"]) or J.HAB_POSGAME & set(k["precisa"]) else None


anterior = {c: a for a, l in D.evolucoes.items() for _, _, c in l}


def familia(sp):
    while sp in anterior:
        sp = anterior[sp]
    saida, fila = [], [sp]
    while fila:
        s = fila.pop(0)
        saida.append(s)
        fila += [c for _, _, c in D.evolucoes.get(s, [])]
    return saida


def fase_especies(por_especie, fixos):
    """A primeira fase em que cada espécie fica disponível: direto, por evolução ou por ovo."""
    fase = {sp: min(1 if x["posGame"] else 0 for x in l) for sp, l in por_especie.items()}
    for sp, l in fixos.items():
        fase[sp] = min([FASES.index(x["fase"]) for x in l] + [fase.get(sp, 9)])
    mudou = True
    while mudou:
        mudou = False
        for de, l in D.evolucoes.items():
            for tipo, valor, para in l:
                if de in fase and de not in J.NAO_EVOLUI.get(J.VERSAO, ()):
                    f = max(fase[de], 3) if tipo in TROCA else max(fase[de], D.fase_evolucao(tipo, valor))
                    if f < fase.get(para, 9):
                        fase[para], mudou = f, True
                if para in fase and D.tem_ovo(para) and max(fase[para], D.FASE_OVO) < fase.get(de, 9):
                    fase[de], mudou = max(fase[para], D.FASE_OVO), True
    return {k: FASES[v] for k, v in fase.items()}


def alcancaveis(versao, diretos):
    """Tudo que uma versão permite ter sozinha ou trocando de ida e volta: o que se pega, as evoluções e os ovos."""
    tem, fila = set(diretos), list(diretos)
    while fila:
        s = fila.pop()
        novos = {p for _, _, p in D.evolucoes.get(s, [])} if s not in J.NAO_EVOLUI.get(versao, ()) else set()
        if s in anterior and D.tem_ovo(s):
            novos.add(anterior[s])
        fila += novos - tem
        tem |= novos
    return tem


def de_antes(fam):
    """Quem não existe em nenhuma versão desta geração, mas vem dos jogos anteriores por troca."""
    saida = []
    for jogo in getattr(J, "DE_ANTES", []):
        for p in json.loads((DADOS / jogo / "pokemon.json").read_text(encoding="utf8"))["lista"]:
            locais = sorted({l["local"] for l in p["locais"]} | {f["local"] for f in p["fixos"]})
            if p["id"] in fam and locais:
                saida.append({"de": p["id"], "nome": p["nome"], "versao": jogo.capitalize(), "locais": locais})
    return saida


def golpes_no_nivel(sp, nivel):
    """Os 4 últimos golpes aprendidos, como o jogo monta um Pokémon selvagem."""
    atuais = []
    for n, m in D.por_nivel[sp]:
        if n <= nivel and m not in atuais:
            atuais = (atuais + [m])[-4:]
    return atuais


def captura(sp, locais, batalhas):
    taxa = D.info[sp]["taxa"]
    chances = [{"bola": b, "cheio": D.chance_captura(taxa, b), "um": D.chance_captura(taxa, b, True)} for b in D.BOLAS]
    cuidados = {}
    for a, b in [(l["min"], l["max"]) for l in locais] + [(b["nivel"], b["nivel"]) for b in batalhas]:
        for n in range(a, b + 1):
            for m in golpes_no_nivel(sp, n):
                if m in D.PERIGOS:
                    cuidados[m] = min(n, cuidados.get(m, 100))
    return {"taxa": taxa, "chances": chances, "recomendada": next((c["bola"] for c in chances if c["um"] >= 50), "Ultra Ball"), "selvagem": bool(locais or batalhas),
            "cuidados": [*D.cuidados_extras(sp, locais), *(f"A partir do nível {n}, pode {D.PERIGOS[m]}." for m, n in cuidados.items())], "status": D.STATUS}


def desenhar_e_salvar(tarefa):
    mid, arq = tarefa
    im = G.desenhar(mid)
    im.save(IMG / "mapas" / arq, optimize=True)
    w, h = tamanho(mid)
    return mid, im.convert("RGB").resize((w * 4, h * 4), Image.Resampling.BOX) if mid in externos or mid in ilhas else None


def desenhar_mapas(cenas, lugar):
    (IMG / "mapas").mkdir(parents=True, exist_ok=True)
    arquivos = {m: f"{m[4:].lower()}{'_' + JOGO if m in J.IMAGEM_PROPRIA else ''}.png" for m in usados}
    fazer = {m: a for m, a in arquivos.items() if JOGO == J.IMAGENS and not SO_DADOS or not (IMG / "mapas" / a).exists()}
    visoes = {c["id"]: Image.new("RGBA", (c["largura"] * 4, c["altura"] * 4)) for c in cenas if "visao" in c}
    if fazer:
        with ProcessPoolExecutor(4) as ex:
            for mid, mini in ex.map(desenhar_e_salvar, fazer.items(), chunksize=8):
                if mini:
                    cena, x, y = lugar[mid]
                    visoes[cena].paste(mini, (x * 4, y * 4))
        for c in cenas:
            if "visao" in c and all(m in fazer for m in externos):
                visoes[c["id"]].save(IMG / "mapas" / c["visao"], optimize=True)
    return arquivos


def main():
    if JOGO == J.IMAGENS and not SO_DADOS:
        shutil.rmtree(SAIDA / "img", ignore_errors=True)
    cenas, lugar = montar()
    portas, marcas, por_mapa = passagens(), marcadores(Caminhos()), D.encontros(G.F)
    por_especie, fixos = defaultdict(list), defaultdict(list)
    for mid, l in por_mapa.items():
        for r in l:
            por_especie[r["especie"]].append({"mapa": mid, "local": nome_mapa(mid), "posGame": fase_mapa(mid) == "posgame", **{k: v for k, v in r.items() if k != "especie"}})
    for mid, l in marcas.items():
        for k in l:
            if "especie" in k:
                pede = {"pede": D.trocas[k["especie"]], "pedeNome": D.nomes[D.trocas[k["especie"]]]} if k["forma"] == "Troca com NPC" else {}
                fixos[k["especie"]].append({"mapa": mid, "local": nome_mapa(mid), "marcador": k["id"], "forma": k["forma"], "nivel": k["nivel"], "fase": fase_marcador(k) or fase_mapa(mid), **pede})
    for sp, onde, nivel, f in D.errantes():
        fixos[sp].append({"mapa": None, "local": onde, "marcador": None, "forma": "Errante", "nivel": nivel, "fase": f})
    for l in fixos.values():
        l.sort(key=lambda x: FASES.index(x["fase"]))

    # em que versões cada um aparece, e onde
    versoes, em_outras = defaultdict(set), defaultdict(set)
    for v, f in G.FONTES.items():
        for mid, l in D.encontros(f).items():
            for r in l:
                versoes[r["especie"]].add(v)
                em_outras[r["especie"]].add((v, nome_mapa(mid)))
        for p in D.presentes(f):
            if p["forma"]:
                mid = f"MAP_{p['mapa']}"
                versoes[f"SPECIES_{p['alvo']}"].add(v)
                em_outras[f"SPECIES_{p['alvo']}"].add((v, (nome_mapa(mid) if mid in mapas else J.LUGAR_DE_OUTRA[p["mapa"]]) + {"Troca com NPC": f" (em troca de {D.nomes['SPECIES_' + p['pede']]})"  if p.get("pede") else ""}.get(p["forma"], "")))
        for sp, onde, *_ in D.errantes(v):
            versoes[sp].add(v)
            em_outras[sp].add((v, onde[0].lower() + onde[1:]))

    tem = {v: alcancaveis(v, {s for s, vs in versoes.items() if v in vs}) for v in J.VERSOES}
    arquivos, lista_mapas, ruas = desenhar_mapas(cenas, lugar), [], {c["id"] for c in cenas if c.get("rua")}
    notas = json.loads((SAIDA / "notas.json").read_text(encoding="utf8"))
    for mid in usados:
        (cena, x, y), (w, h) = lugar[mid], tamanho(mid)
        for k in marcas[mid]:
            if fase_marcador(k):
                k["fase"] = fase_marcador(k)
        lista_mapas.append({"id": mid, "nome": nome_mapa(mid), "curto": (nome_curto(mid) or nome_mapa(mid)) if cena not in ruas else nome_mapa(mid), "cena": cena, "x": x, "y": y, "w": w, "h": h,
                            "img": arquivos[mid], "fase": fase_mapa(mid), "escuro": bool(mapas[mid].get("requires_flash")), "marcadores": marcas[mid], "encontros": por_mapa.get(mid, []), "passagens": portas[mid],
                            "aviso": next((t for r, t in notas["areas"] if re.search(r, mid)), None)})

    fase = fase_especies(por_especie, fixos)
    lista = {s for s in fase if fase[s] != "troca" or s[8:] in D.regional} | {f"SPECIES_{n}" for n in D.regional}
    dados = []
    for s in sorted(lista, key=lambda s: (D.regional.get(s[8:], 999), D.nacional[s[8:]])):
        i, fam = D.info[s], familia(s)
        locais = sorted(por_especie.get(s, []), key=lambda l: (l["posGame"], -l["chance"] * D.facilidade(l["metodo"]), l["min"]))
        t1, t2 = i["tipos"][0], i["tipos"][-1]
        d = {"id": s, "nome": D.nomes[s], "nacional": D.nacional[s[8:]], "regional": D.regional.get(s[8:]), "tipos": i["tipos"], "habilidades": [], "stats": i["stats"], "locais": locais, "fixos": fixos.get(s, []),
             "anterior": anterior.get(s), "evolui": evolui(s), "familia": fam, "versoes": [v for v in J.VERSOES if s in tem[v]],
             "defesas": {a: D.efic.get((a, t1), 1) * (D.efic.get((a, t2), 1) if t2 != t1 else 1) for a in D.TIPOS},
             "captura": captura(s, locais, [f for f in fixos.get(s, []) if f["forma"] in ("Batalha única", "Errante")]), "itensSelvagem": D.itens_selvagens.get(s, []),
             "golpes": {"nivel": D.por_nivel[s], "maquina": sorted(D.maquinas(s), key=lambda x: (x[0][0] == "H", x[0])), "ovo": D.ovo.get(fam[0], []), "tutor": D.tutor.get(s, [])},
             "img": D.imagem(s), "fase": fase.get(s, "fora")}
        if d["fase"] == "fora":
            d["trazer"] = [{"de": x, "nome": D.nomes[x], "versao": v, "locais": sorted({o for vv, o in em_outras[x] if vv == v})} for x in fam for v in J.VERSOES if v != J.VERSAO and (s in alcancaveis(v, {x})) and any(vv == v for vv, _ in em_outras[x])]
            if not d["trazer"]:
                d["trazer"] = de_antes(fam)
        d["secao"] = "regional" if d["regional"] else "historia" if d["fase"] == "historia" else "posgame"
        dados.append(d)
    parentes = {s for d in dados for s in d["familia"]} - lista
    if not SO_DADOS or not (IMG / "pokemon").exists():
        for s in [*lista, *parentes]:
            D.sprites(s, IMG)

    usados_i = {k["item"] for l in marcas.values() for k in l if "item" in k} | {e["item"] for d in dados for e in d["evolui"] if e["item"]} | {i["item"] for d in dados for i in d["itensSelvagem"]}
    usados_i |= {i for n in notas["pokemon"].values() for i in n.get("itens", [])}
    venda = D.lojas()
    usados_i |= {i for i in venda if i.startswith("ITEM_TM_") or i.endswith("_STONE")}
    onde = defaultdict(list)
    COMO = {"item": "", "tm": "", "escondido": "escondido", "berry": D.COMO_BERRY, "npc": "com um personagem"}
    for m in lista_mapas:
        for k in m["marcadores"]:
            if "item" in k:
                onde[k["item"]].append({"local": m["nome"], "mapa": m["id"], "marcador": k["id"], "como": "com um personagem" if k["id"].startswith("NPC_") and k["tipo"] == "tm" else COMO[k["tipo"]]})
    for i, l in venda.items():
        onde[i] += [{"local": nome_mapa(m), "mapa": m, "marcador": None, "como": "à venda" + como} for m, como in dict.fromkeys(l)]
    for d in (d for d in dados if d["locais"]):
        for i in d["itensSelvagem"]:
            onde[i["item"]].append({"local": d["nome"], "mapa": None, "marcador": None, "especie": d["id"], "como": f"segurado, {str(i['chance']).replace('.', ',')}% dos selvagens"})
    for i in usados_i:
        D.salvar_icone(i, IMG / "itens" / f"{i[5:].lower()}.png")
    mv = {m for d in dados for m in [x[1] for x in d["golpes"]["nivel"]] + [x[1] for x in d["golpes"]["maquina"]] + d["golpes"]["ovo"] + d["golpes"]["tutor"]}
    gravar(SAIDA / "mapas.json", {"jogo": {"versao": J.VERSAO, "versoes": J.VERSOES, "regiao": J.REGIAO, "geracao": J.GERACAO, "mostrarFora": J.MOSTRAR_FORA, "imagens": J.IMAGENS, "dayCare": J.DAY_CARE}, "cenas": cenas, "mapas": lista_mapas})
    gravar(SAIDA / "pokemon.json", {"lista": dados, "parentes": [{"id": s, "nome": D.nomes[s], "img": D.imagem(s), "nacional": D.nacional[s[8:]], "evolui": evolui(s, usados_i)} for s in sorted(parentes)],
                                    "eficacia": {a: {d: D.efic[a, d] for d in D.TIPOS if (a, d) in D.efic} for a in D.TIPOS}})
    gravar(SAIDA / "golpes.json", {m: D.golpes[m] for m in sorted(mv)})
    gravar(SAIDA / "itens.json", {i: {**D.itens[i], "onde": onde[i], "img": i[5:].lower()} for i in sorted(usados_i)})
    print("sem tradução:", traduzir(SAIDA) or "nada")
    print(len(cenas), "cenas,", len(lista_mapas), "mapas,", len(dados), "Pokémon,", len(mv), "golpes,", len(usados_i), "itens")
    print(Counter(k["tipo"] for l in marcas.values() for k in l), Counter((d["secao"], d["fase"]) for d in dados), "parentes:", sorted(parentes))
    print("fora:", [(d["nome"], bool(d["trazer"])) for d in dados if d["fase"] == "fora"], "troca:", [d["nome"] for d in dados if d["fase"] == "troca"])
    print("sem caminho exato:", [k["id"] for l in marcas.values() for k in l if not k["exato"]])


def evolui(s, so=None):
    return [{"para": p, "como": D.texto_evolucao(t, v, p), "item": v if str(v).startswith("ITEM_") and (so is None or v in so) else None} for t, v, p in D.evolucoes.get(s, [])]


if __name__ == "__main__":
    main()
