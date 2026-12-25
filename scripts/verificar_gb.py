"""Confere os dados dos jogos de Game Boy: contagens contra a decompilação e valores contra a PokéAPI (segunda fonte).

Uso: python scripts/verificar_gb.py red|blue|yellow|gold|silver|crystal [--sem-api]
"""
import importlib
import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from comum import DADOS, J, JOGO
from pokeapi import api, slug

E, IMG = DADOS / JOGO, DADOS / J.IMAGENS / "img"
GRUPO = {"red": "red-blue", "blue": "red-blue", "gold": "gold-silver", "silver": "gold-silver"}.get(JOGO, JOGO)
mapas, pokemon, golpes, itens, notas = (json.loads((E / f"{n}.json").read_text(encoding="utf8")) for n in ("mapas", "pokemon", "golpes", "itens", "notas"))
parentes, pokemon = {p["id"] for p in pokemon["parentes"]}, pokemon["lista"]
porId = {p["id"]: p for p in pokemon}
falhas, feitas = [], 0
simples = lambda a: re.sub(r"[^a-z0-9]", "", a.lower())


def conferir(ok, texto):
    global feitas
    feitas += 1
    if not ok:
        falhas.append(texto)


# ---------------- 1. contagens direto dos arquivos, sem usar o extrator
ids_mapas = {m["id"] for m in mapas["mapas"]}
todos = [k for m in mapas["mapas"] for k in m["marcadores"]]
conferir(len({k["id"] for k in todos}) == len(todos), "marcador com id repetido")
importlib.import_module(f"conferir_{J.MOTOR}").contagens(mapas, porId, itens, conferir)

# ---------------- 2. páginas completas e imagens
for p in pokemon:
    n = p["id"]
    conferir(bool(p["golpes"]["nivel"] and p["tipos"]), f"{n}: página incompleta")
    conferir(bool(p["locais"] or p["anterior"] or p["fixos"] or p.get("trazer") or len(p["familia"]) > 1 or n == "SPECIES_MEW"), f"{n}: sem forma de obter")
    for f in (f"pokemon/{p['img']}_normal.png", f"icones/{p['img']}.png", *([f"pokemon/{p['img']}_shiny.png"] if J.GERACAO > 1 else [])):
        conferir((IMG / f).exists(), f"{n}: falta {f}")
    conferir(all(x in porId or x in parentes for x in p["familia"]), f"{n}: família com Pokémon sem nome")
    conferir(bool(p["versoes"] or p.get("trazer")) or n == "SPECIES_MEW", f"{n}: sem versão")
conferir(sorted(p["regional"] for p in pokemon if p["regional"]) == list(range(1, {1: 152, 2: 252}[J.GERACAO])), "Pokédex regional incompleta")
sem_dono = [*(set(notas["marcadores"]) - {k["id"] for k in todos}), *(set(notas["pokemon"]) - set(porId)), *(r for r, _ in notas["areas"] if not any(re.search(r, m) for m in ids_mapas))]
conferir(not sem_dono, f"notas sem dono: {sem_dono}")
print("requisitos sem explicação:", sorted({n for k in todos for n in [*k["precisa"], *(x for o in k["ou"] for x in o)]} - set(notas["requisitos"])))
print("presentes sem nota:", [k["id"] for k in todos if k["id"].startswith("NPC_") and k["id"] not in notas["marcadores"]])
for i, it in itens.items():
    conferir((IMG / f"itens/{it['img']}.png").exists(), f"{i}: sem ícone")
for m in mapas["mapas"]:
    conferir((IMG / "mapas" / m["img"]).exists(), f"{m['id']}: sem imagem")

# ---------------- 3. PokéAPI
if "--sem-api" not in sys.argv:
    ORDEM = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix"]
    ger = lambda x: ORDEM.index(x["generation"]["name"].split("-")[1]) + 1

    def antigo(lista, chave):
        """Valor que valia nesta geração, se a PokéAPI registra mudança depois."""
        validos = [x for x in lista or [] if ger(x) >= J.GERACAO]
        return min(validos, key=ger)[chave] if validos else None

    METODO = {"Grama": "walk", "Andando": "walk", "Surf": "surf", "Old Rod": "old-rod", "Good Rod": "good-rod", "Super Rod": "super-rod", "Rock Smash": "rock-smash"}
    deles = defaultdict(dict)
    with ThreadPoolExecutor(4) as ex:
        dados = list(ex.map(lambda p: (p, api(f"pokemon/{p['nacional']}"), api(f"pokemon-species/{p['nacional']}"), api(f"pokemon/{p['nacional']}/encounters")), pokemon))
    for p, a, s, onde in dados:
        n = p["nome"]
        conferir(simples(s["name"]) == simples(p["id"][8:]), f"{n}: número nacional {s['name']}")
        tipos = [t["type"]["name"] for t in antigo(a["past_types"], "types") or a["types"]]
        conferir(tipos == [t.lower() for t in p["tipos"]], f"{n}: tipos {p['tipos']} x {tipos}")
        st = {x["stat"]["name"]: x["base_stat"] for x in a["stats"]}
        for x in sorted((x for x in a.get("past_stats") or [] if ger(x) >= J.GERACAO), key=lambda x: -ger(x)):
            st |= {y["stat"]["name"]: y["base_stat"] for y in x["stats"]}
        meus = {{"HP": "hp", "SpAttack": "special-attack", "SpDefense": "special-defense"}.get(k, k.lower()): v for k, v in p["stats"].items()}
        conferir({k: st.get(k) for k in meus} == meus, f"{n}: stats {meus} x {st}")
        conferir(s["capture_rate"] == p["captura"]["taxa"], f"{n}: taxa de captura {p['captura']['taxa']} x {s['capture_rate']}")
        por = {"level-up": set(), "machine": set(), **({"egg": set(), "tutor": set()} if J.GERACAO > 1 else {})}
        for m in a["moves"]:
            for v in m["version_group_details"]:
                if v["version_group"]["name"] == GRUPO and (met := v["move_learn_method"]["name"]) in por:
                    por[met].add((v["level_learned_at"], m["move"]["name"]) if met == "level-up" else m["move"]["name"])
        for k, v in {"level-up": {(l, slug(m)) for l, m in p["golpes"]["nivel"]}, "machine": {slug(m) for _, m in p["golpes"]["maquina"]}, **({"egg": {slug(m) for m in p["golpes"]["ovo"]} if not p["anterior"] else por["egg"], "tutor": {slug(m) for m in p["golpes"]["tutor"]}} if J.GERACAO > 1 else {})}.items():
            conferir(v == por[k], f"{n}: golpes ({k}) só aqui {sorted(v - por[k])}, só na PokéAPI {sorted(por[k] - v)}")
        for v in J.VERSOES:
            la = any(d["version"]["name"] == v.lower() for o in onde or [] for d in o["version_details"])
            if la:
                conferir(v in p["versoes"], f"{n}: a PokéAPI mostra em {v} e nós não")
                conferir(v.lower() != JOGO or p["fase"] != "fora", f"{n}: a PokéAPI mostra neste jogo e nós não")
        for o in onde or []:
            for v in o["version_details"]:
                for d in v["encounter_details"] if v["version"]["name"] == JOGO else []:
                    cond = {c["name"] for c in d["condition_values"]}
                    if d["method"]["name"] in METODO.values() and "swarm-yes" not in cond:
                        r = deles[o["location_area"]["name"]].setdefault((p["id"], d["method"]["name"]), [[0, 0, 0], 100, 0])
                        horas = [i for i, h in enumerate(("time-morning", "time-day", "time-night")) if h in cond]
                        for i in horas or (0, 1, 2):
                            r[0][i] += d["chance"]
                        r[1], r[2] = min(r[1], d["min_level"]), max(r[2], d["max_level"])
    for t in deles.values():  # quando a chance muda com a hora, vale a maior, como no app
        for r in t.values():
            r[0] = max(r[0])
    nossos = {m["id"]: t for m in mapas["mapas"] if (t := {(r["especie"], METODO[r["metodo"]]): [r["chance"], r["min"], r["max"]] for r in m["encontros"] if r["metodo"] in METODO})}
    # a PokéAPI arredonda as chances por vaga (20, 20, 15, 10…); o jogo usa 51, 51, 39, 25… de 256
    igual = lambda a, b: a.keys() == b.keys() and all(abs(a[k][0] - b[k][0]) <= 1.5 and a[k][1:] == b[k][1:] for k in a)
    resto, usadas = dict(nossos), set()
    for area, t in deles.items():
        for i in [i for i, x in nossos.items() if igual(x, t)]:
            resto.pop(i, None)
            usadas.add(area)
    print(f"encontros: {len(nossos)} áreas nossas, {len(nossos) - len(resto)} iguais às da PokéAPI")
    print("áreas da PokéAPI sem par:", sorted(a for a in deles if a not in usadas))
    feitas += len(nossos)
    for i, t in resto.items():
        c = max((a for a in deles if a not in usadas), key=lambda a: sum(k in deles[a] and deles[a][k][1:] == v[1:] for k, v in t.items()), default=None)
        d = deles.get(c, {})
        print(f"  {i} x {c}: aqui", {k: v for k, v in t.items() if k not in d or not igual({k: v}, {k: d[k]})}, "lá", {k: v for k, v in d.items() if k not in t or not igual({k: v}, {k: t[k]})})

    ATE = ["red-blue", "yellow", "gold-silver", "crystal", "ruby-sapphire", "emerald", "firered-leafgreen"][:{1: 2, 2: 4}[J.GERACAO]]
    with ThreadPoolExecutor(4) as ex:
        for m, a in ex.map(lambda m: (m, api(f"move/{slug(m)}")), golpes):
            if a is None:
                conferir(False, f"{m}: não achei na PokéAPI")
                continue
            # past_values guarda o valor que valia ANTES da versão indicada; vale o primeiro depois desta geração
            v = {"power": a["power"], "accuracy": a["accuracy"], "pp": a["pp"], "type": a["type"]["name"]}
            for pv in sorted(a["past_values"], key=lambda x: -int(x["version_group"]["url"].rstrip("/").split("/")[-1])):
                if pv["version_group"]["name"] not in ATE:
                    v |= {k: (pv[k]["name"] if k == "type" else pv[k]) for k in v if pv[k] is not None}
            g = golpes[m]
            conferir((g["pp"], g["tipo"].lower().replace("curse", "unknown")) == (v["pp"], v["type"]), f"{m}: PP/tipo {g['pp']} {g['tipo']} x {v}")
            conferir(g["poder"] <= 1 or g["poder"] == v["power"], f"{m}: poder {g['poder']} x {v['power']}")
            conferir((g["precisao"] or None) == v["accuracy"] or v["accuracy"] is None, f"{m}: precisão {g['precisao']} x {v['accuracy']}")

# diferenças já investigadas: a PokéAPI guarda a taxa das gerações seguintes
EXPLICADAS = {"Raticate: taxa de captura 90 x 127": "o código do jogo diz 90; PokéAPI e Serebii repetem o valor das gerações seguintes", "Dragonair: taxa de captura 27 x 45": "valor só do Yellow", "Dragonite: taxa de captura 9 x 45": "valor só do Yellow"}
explicadas = [f for f in falhas if f in EXPLICADAS]
falhas = [f for f in falhas if f not in explicadas]
print(f"{feitas} conferências, {len(falhas)} diferenças sem explicação, {len(explicadas)} explicadas")
print(*(f"  explicada: {f} -> {EXPLICADAS[f]}" for f in explicadas), sep="\n")
print("\n".join(falhas))
sys.exit(bool(falhas))
