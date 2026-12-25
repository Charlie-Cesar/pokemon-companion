"""Confere os dados gerados: contagens contra a decompilação e valores contra a PokéAPI (segunda fonte).

Uso: python scripts/verificar.py emerald|firered|leafgreen|ruby|sapphire [--sem-api]
"""
import json
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from comum import BASE, DADOS, FONTE, J, JOGO, gravar

CACHE = FONTE / "pokeapi"
E, IMG = DADOS / JOGO, DADOS / J.IMAGENS / "img"
DEX, GRUPO = J.REGIAO.lower(), {"emerald": "emerald", "ruby": "ruby-sapphire", "sapphire": "ruby-sapphire"}.get(JOGO, "firered-leafgreen")  # nomes na PokéAPI
ler = lambda n: json.loads((E / n).read_text(encoding="utf8"))
mapas, pokemon, golpes, itens, notas = (ler(f"{n}.json") for n in ("mapas", "pokemon", "golpes", "itens", "notas"))
parentes, pokemon = {p["id"] for p in pokemon["parentes"]}, pokemon["lista"]
falhas, feitas = [], 0


def conferir(ok, texto):
    global feitas
    feitas += 1
    if not ok:
        falhas.append(texto)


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


RENOMEADOS = {"faint-attack": "feint-attack", "smelling-salt": "smelling-salts", "hi-jump-kick": "high-jump-kick"}  # grafia trocada depois da Geração III


def slug(s):
    s = s.lower().replace("_", "-").removeprefix("move-").removeprefix("item-")
    return RENOMEADOS.get(s, s)


# ---------------- 1. contagens direto dos arquivos, sem usar o extrator
bruto = {}
for p in (BASE / "data/maps").glob("*/map.json"):
    m = json.loads(p.read_text(encoding="utf8"))
    bruto[m["id"]] = m
bolas = set(re.findall(r"(\w+)::\s*\n\s*finditem", (BASE / "data/scripts/item_ball_scripts.inc").read_text(encoding="utf8")))
enc = {}
for e in json.loads((BASE / "src/data/wild_encounters.json").read_text(encoding="utf8"))["wild_encounter_groups"][0]["encounters"]:
    if JOGO == "emerald" or e["base_label"].endswith("_" + J.VERSAO):
        enc.setdefault(e["map"], e)
porId = {p["id"]: p for p in pokemon}
VAGAS = {"land_mons": 1, "water_mons": 1, "rock_smash_mons": 1, "fishing_mons": 3}
ids_mapas = {m["id"] for m in mapas["mapas"]}
arvores = set(re.findall(r"setberrytree (\w+)", (BASE / "data/scripts/new_game.inc").read_text(encoding="utf8"))) if J.REGIAO == "Hoenn" else set()
fichas = lambda x: x.get("item") == "ITEM_NONE"  # fichas do Game Corner, que não são um item
todos = [k for m in mapas["mapas"] for k in m["marcadores"]]
conferir(len({k["id"] for k in todos}) == len(todos), "marcador com id repetido")
for m in mapas["mapas"]:
    b, k = bruto[m["id"]], m["marcadores"]
    chao = [x for x in k if not x["id"].startswith("NPC_")]
    qtd = lambda t: sum(x["tipo"] in t for x in chao)
    objs = [o for o in b.get("object_events", []) if o.get("type") != "clone"]
    if "shared_events_map" in b:
        continue
    conferir(qtd({"item", "tm"}) == sum(o["script"] in bolas for o in objs), f"{m['id']}: itens visíveis")
    conferir(qtd({"berry"}) == sum("BERRY_TREE" in o["graphics_id"] and o["trainer_sight_or_berry_tree_id"] in arvores for o in objs), f"{m['id']}: berries")
    conferir(qtd({"escondido"}) == sum(x["type"] == "hidden_item" and not fichas(x) for x in b.get("bg_events", [])), f"{m['id']}: escondidos")
    pontos = {(o["x"], o["y"]) for o in objs + b.get("bg_events", []) + b.get("coord_events", [])}
    for x in k:
        conferir((x["x"], x["y"]) in pontos, f"{x['id']}: posição não bate com nenhum evento do mapa")
        conferir(bool(x["caminho"]), f"{x['id']}: sem caminho")
        conferir(x["especie"] in porId if x.get("especie") else x["item"] in itens, f"{x['id']}: sem ficha")
    for w in m["passagens"]:
        conferir(w["para"] in ids_mapas, f"{m['id']}: passagem para fora")
    e = enc.get(m["id"], {})
    normais = [r for r in m["encontros"] if r["metodo"] != "Pesca especial"]
    conferir(sum(r["chance"] for r in normais) == sum(VAGAS[t] for t in VAGAS if t in e) * 100, f"{m['id']}: as chances não somam 100% por método")
    conferir({r["especie"] for r in normais} == {x["species"] for t in VAGAS if t in e for x in e[t]["mons"]}, f"{m['id']}: espécies")
    conferir({r["especie"] for r in m["encontros"]} <= set(porId), f"{m['id']}: Pokémon sem página")
fora_do_app = {mid: b for mid, b in bruto.items() if mid not in ids_mapas and not getattr(J, "SO_NA_OUTRA", re.compile("^$")).search(mid)}
perdidos = [(mid, o["script"]) for mid, b in fora_do_app.items() for o in b.get("object_events", []) if o.get("script") in bolas]
perdidos += [(mid, x["item"]) for mid, b in fora_do_app.items() for x in b.get("bg_events", []) if x["type"] == "hidden_item" and not fichas(x)]
conferir(not perdidos, f"itens em mapas que ficaram de fora: {perdidos}")
sobra = {m for m in set(enc) - ids_mapas if "UNUSED" not in m}
conferir(not sobra, f"encontros em mapas que ficaram de fora: {sorted(sobra)}")

# ---------------- 2. páginas completas e imagens
NENHUMA = {"SPECIES_JIRACHI"} if J.REGIAO == "Hoenn" else {"SPECIES_MEW"}  # não existe em nenhuma das versões do grupo
for p in pokemon:
    n = p["id"]
    conferir(bool(p["golpes"]["nivel"] and p["habilidades"] and p["tipos"]), f"{n}: página incompleta")
    conferir(bool(p["locais"] or p["anterior"] or p["fixos"] or p.get("trazer") or notas["pokemon"].get(n, {}).get("passos") or len(p["familia"]) > 1 or n in NENHUMA or p["fase"] == "fora" and not J.MOSTRAR_FORA), f"{n}: sem forma de obter")
    for f in (f"pokemon/{p['img']}_normal.png", f"pokemon/{p['img']}_shiny.png", f"icones/{p['img']}.png"):
        conferir((IMG / f).exists(), f"{n}: falta {f}")
    conferir(all(x in porId or x in parentes for x in p["familia"]), f"{n}: família com Pokémon sem nome")
    conferir((p["secao"] == "regional") == (p["regional"] is not None), f"{n}: seção errada")
    conferir(bool(p["versoes"]) or n in NENHUMA, f"{n}: sem versão")
conferir(sorted(p["regional"] for p in pokemon if p["regional"]) == list(range(1, {"Hoenn": 203, "Kanto": 152}[J.REGIAO])), "Pokédex regional incompleta")
sys_ids = {k["id"] for k in todos}
sem_dono = [*(set(notas["marcadores"]) - sys_ids), *(set(notas["pokemon"]) - set(porId)), *(r for r, _ in notas["areas"] if not any(re.search(r, m) for m in ids_mapas))]
conferir(not sem_dono, f"notas sem dono: {sem_dono}")
pedidos = {n for k in todos for n in [*k["precisa"], *(x for o in k["ou"] for x in o)]} - set(notas["requisitos"])
print("requisitos sem explicação:", sorted(pedidos))
print("presentes sem nota:", [k["id"] for k in todos if k["id"].startswith("NPC_") and k["id"] not in notas["marcadores"]])
for i, it in itens.items():
    conferir((IMG / f"itens/{it['img']}.png").exists(), f"{i}: sem ícone")
for m in mapas["mapas"]:
    conferir((IMG / "mapas" / m["img"]).exists(), f"{m['id']}: sem imagem")

# ---------------- 3. PokéAPI
if "--sem-api" not in sys.argv:
    def baixar(p):
        n = p["nacional"]
        return p, api(f"pokemon/{'deoxys-' + FORMA if n == 386 and FORMA != 'normal' else n}"), api(f"pokemon-species/{n}"), api(f"pokemon/{n}/encounters")

    FORMA = {"emerald": "speed", "firered": "attack", "leafgreen": "defense", "ruby": "normal", "sapphire": "normal"}[JOGO]
    ORDEM = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix"]

    def antigo(lista, chave):
        """Valor que valia na Geração III, se a PokéAPI registra mudança depois."""
        validos = [x for x in lista or [] if ORDEM.index(x["generation"]["name"].split("-")[1]) >= 2]
        return min(validos, key=lambda x: ORDEM.index(x["generation"]["name"].split("-")[1]))[chave] if validos else None

    METODO = {"Grama": "walk", "Andando": "walk", "Surf": "surf", "Old Rod": "old-rod", "Good Rod": "good-rod", "Super Rod": "super-rod", "Rock Smash": "rock-smash"}
    from collections import defaultdict
    deles, falhas_area = defaultdict(dict), []
    with ThreadPoolExecutor(4) as ex:
        dados = list(ex.map(baixar, pokemon))
    for p, a, s, onde in dados:
        n = p["nome"]
        conferir(s["id"] == p["nacional"] and slug(s["name"]) == slug(p["id"][8:]), f"{n}: número nacional")
        dex = {d["pokedex"]["name"]: d["entry_number"] for d in s["pokedex_numbers"]}
        conferir(dex.get(DEX) == p["regional"], f"{n}: número regional {p['regional']} x {dex.get(DEX)}")
        tipos = [t["type"]["name"] for t in antigo(a["past_types"], "types") or a["types"]]
        conferir(tipos == [t.lower() for t in p["tipos"]], f"{n}: tipos {p['tipos']} x {tipos}")
        st = {x["stat"]["name"]: x["base_stat"] for x in a["stats"]} | {x["stat"]["name"]: x["base_stat"] for x in antigo(a.get("past_stats"), "stats") or []}
        meus = dict(zip(("hp", "attack", "defense", "special-attack", "special-defense", "speed"), p["stats"].values()))
        conferir({k: st[k] for k in meus} == meus, f"{n}: stats {meus} x {st}")
        conferir(s["capture_rate"] == p["captura"]["taxa"], f"{n}: taxa de captura {p['captura']['taxa']} x {s['capture_rate']}")
        por = {"level-up": set(), "machine": set(), "tutor": set(), "egg": set()}
        for m in a["moves"]:
            for v in m["version_group_details"]:
                if v["version_group"]["name"] == GRUPO and v["move_learn_method"]["name"] in por:
                    met = v["move_learn_method"]["name"]
                    por[met].add((v["level_learned_at"], m["move"]["name"]) if met == "level-up" else m["move"]["name"])
        g = p["golpes"]
        meu = {"level-up": {(l, slug(m)) for l, m in g["nivel"]}, "machine": {slug(m) for _, m in g["maquina"]}, "tutor": {slug(m) for m in g["tutor"]}}
        if not p["anterior"] and p["id"] != "SPECIES_DEOXYS":
            meu["egg"] = {slug(m) for m in g["ovo"]}
        for k, v in meu.items():
            conferir(v == por[k], f"{n}: golpes ({k}) só aqui {sorted(v - por[k])}, só na PokéAPI {sorted(por[k] - v)}")
        carrega = {(h["item"]["name"], d["rarity"]) for h in a["held_items"] for d in h["version_details"] if d["version"]["name"] == JOGO}
        meus_i = {(slug(i["item"]), i["chance"]) for i in p["itensSelvagem"]}
        conferir(meus_i == carrega, f"{n}: itens selvagem {meus_i} x {carrega}")
        # encontros: soma por área e método; a PokéAPI não separa todos os andares do mesmo jeito
        for o in onde or []:
            for v in o["version_details"]:
                if v["version"]["name"] == JOGO:
                    for d in v["encounter_details"]:
                        r = deles[o["location_area"]["name"]].setdefault((p["id"], d["method"]["name"]), [0, 100, 0])
                        r[0] += d["chance"]
                        r[1], r[2] = min(r[1], d["min_level"]), max(r[2], d["max_level"])

    nossos = {}
    for m in mapas["mapas"]:
        t = {(r["especie"], METODO[r["metodo"]]): [r["chance"], r["min"], r["max"]] for r in m["encontros"] if r["metodo"] in METODO}
        if t:
            nossos[m["id"]] = t
    # quem a PokéAPI põe neste jogo tem de estar na nossa lista, e quem dizemos que não existe não pode aparecer lá
    def aparece(n):
        return n, {v["version"]["name"] for o in api(f"pokemon/{n}/encounters") or [] for v in o["version_details"]}
    with ThreadPoolExecutor(4) as ex:
        versoes_api = dict(ex.map(aparece, range(1, 387)))
    por_nac = {p["nacional"]: p for p in pokemon}
    for n, vs in versoes_api.items():
        if JOGO in vs:
            conferir(n in por_nac and por_nac[n]["fase"] != "fora", f"nº {n}: a PokéAPI mostra neste jogo e nós não")
        for v in J.VERSOES:
            if n in por_nac and v.lower() in vs:
                conferir(v in por_nac[n]["versoes"], f"{por_nac[n]['nome']}: a PokéAPI mostra em {v} e nós não")
    iguais, resto = {}, dict(nossos)
    for area, t in deles.items():
        t = {k: v for k, v in t.items() if k[1] in METODO.values()}
        par = [i for i, x in nossos.items() if x == t]
        if par:
            iguais[area] = par
            for i in par:
                resto.pop(i, None)
    simples = lambda a: re.sub(r"[^a-z0-9]", "", a.lower())
    nomeados = 0
    for area, par in iguais.items():
        for i in par:
            nomeados += simples(area.removeprefix(DEX + "-").removesuffix("-area")) == simples(i.removeprefix("MAP_"))
    trocados = [(a, p) for a, p in iguais.items() if any(simples("MAP_" + a.removeprefix(DEX + "-").removesuffix("-area")) == simples(m) for m in nossos)
                and not any(simples("MAP_" + a.removeprefix(DEX + "-").removesuffix("-area")) == simples(m) for m in p)]
    conferir(not trocados, f"áreas com o conteúdo de outra: {trocados}")
    print("com o mesmo nome:", nomeados, "| áreas da PokéAPI sem par:", {a: t for a, t in deles.items() if a not in iguais and any(k[1] in METODO.values() for k in t)})
    print(f"encontros: {len(nossos)} áreas nossas, {len(nossos) - len(resto)} idênticas a alguma da PokéAPI")
    for i, t in resto.items():
        cand = max((a for a in deles if a not in iguais), key=lambda a: len(set(map(str, deles[a].items())) & set(map(str, t.items()))), default=None)
        falhas_area.append((i, cand, {k: v for k, v in t.items() if deles.get(cand, {}).get(k) != v}, {k: v for k, v in deles.get(cand, {}).items() if t.get(k) != v}))
    feitas += len(nossos)

    def baixar_golpe(m):
        return m, api(f"move/{slug(m)}")

    GRUPO3 = {"red-blue", "yellow", "gold-silver", "crystal", "ruby-sapphire", "emerald", "firered-leafgreen"}
    with ThreadPoolExecutor(4) as ex:
        for m, a in ex.map(baixar_golpe, golpes):
            if a is None:
                conferir(False, f"{m}: não achei na PokéAPI")
                continue
            # past_values guarda o valor que valia ANTES da versão indicada; vale o primeiro depois da Geração III
            v = {"power": a["power"], "accuracy": a["accuracy"], "pp": a["pp"], "type": a["type"]["name"]}
            for pv in sorted(a["past_values"], key=lambda x: -int(x["version_group"]["url"].rstrip("/").split("/")[-1])):
                if pv["version_group"]["name"] not in GRUPO3:
                    v |= {k: (pv[k]["name"] if k == "type" else pv[k]) for k in v if pv[k] is not None}
            g = golpes[m]
            conferir((g["pp"], g["tipo"].lower()) == (v["pp"], v["type"]), f"{m}: PP/tipo {g['pp']} {g['tipo']} x {v}")
            conferir(g["poder"] <= 1 or g["poder"] == v["power"], f"{m}: poder {g['poder']} x {v['power']}")
            conferir((g["precisao"] or None) == v["accuracy"] or v["accuracy"] is None, f"{m}: precisão {g['precisao']} x {v['accuracy']}")

# diferenças já investigadas: a PokéAPI guarda o valor das gerações atuais, ou conta distribuição de fora do jogo
EXPLICADAS = {
    "Kyogre: taxa de captura 5 x 3": "Gen III é 5 (Serebii confirma)", "Groudon: taxa de captura 5 x 3": "Gen III é 5, como Kyogre",
    "Rayquaza: taxa de captura 3 x 45": "Gen III é 3 (Serebii confirma)", "MOVE_LUSTER_PURGE: poder 70 x 95": "valor da Gen III",
    "MOVE_SPIT_UP": "poder variável", "MOVE_CURSE": "tipo ??? nos dois", "nº 385": "Jirachi do disco bônus, não está no jogo", "nº 251": "Celebi do disco bônus japonês, não está no jogo",
    **({f"nº {n}:": "tabela de evento da Altering Cave, nunca distribuída neste jogo" for n in (179, 190, 204, 213, 216, 228, 234, 235)} if J.REGIAO == "Kanto" else {}), "Jirachi: a PokéAPI mostra": "disco bônus, não está no jogo"}
explicadas = [f for f in falhas if any(f.startswith(k) for k in EXPLICADAS)]
falhas = [f for f in falhas if f not in explicadas]
print(f"{feitas} conferências, {len(falhas)} diferenças sem explicação, {len(explicadas)} explicadas")
print(*(f"  explicada: {f} -> {next(v for k, v in EXPLICADAS.items() if f.startswith(k))}" for f in explicadas), sep="\n")
print("\n".join(falhas))
sem_par = [f[0] for f in globals().get("falhas_area", [])]
if sem_par:
    print("áreas que a PokéAPI não tem (só conferidas no código do jogo):", ", ".join(sem_par))
sys.exit(bool(falhas))
