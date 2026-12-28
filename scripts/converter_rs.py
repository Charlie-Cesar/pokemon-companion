"""Reescreve o pokeruby nos nomes e formatos do pokeemerald, para o mesmo extrator servir aos dois.

Gera fonte/convertido/ruby e fonte/convertido/sapphire. Nenhum valor é digitado aqui: tudo sai da decompilação do Ruby
(só os ícones de itens vêm do Emerald, porque o Ruby não tem ícones na mochila).
Uso: python converter_rs.py
"""
import json
import re
import shutil
import struct
from pathlib import Path

FONTE = Path(__file__).resolve().parent.parent / "fonte"
RUBY, EMERALD, DESTINO = FONTE / "pokeruby", FONTE / "pokeemerald", FONTE / "convertido"
SUB = {"UNDERWATER1": "UNDERWATER_ROUTE124", "UNDERWATER2": "UNDERWATER_ROUTE126", "UNDERWATER3": "UNDERWATER_ROUTE127", "UNDERWATER4": "UNDERWATER_ROUTE128"}
NOME_SUB = {"Underwater1": "Underwater_Route124", "Underwater2": "Underwater_Route126", "Underwater3": "Underwater_Route127", "Underwater4": "Underwater_Route128"}
TERRENOS = {"MB_UNUSED_EASTWARD_CURRENT": "MB_EASTWARD_CURRENT", "MB_SEMI_DEEP_WATER": "MB_INTERIOR_DEEP_WATER", "MB_UNUSED_DEEP_WATER": "MB_DEEP_WATER"}
TROCAS = {"RustboroCity_House1": 0, "FortreeCity_House1": 1, "PacifidlogTown_House3": 2}  # número da troca, lido em cada script e conferido abaixo


def escolher(texto, define):
    """Fica só com a parte do código que entra na versão americana pedida (RUBY ou SAPPHIRE)."""
    ligados = {define, "ENGLISH"}
    saida, pilha = [], []
    for l in texto.splitlines():
        m = re.match(r"\s*[#.](ifdef|ifndef|if|elif|elseif|else|endif|endc)\b(.*)", l)
        if not m:
            if all(p[0] for p in pilha):
                saida.append(l)
            continue
        cmd, cond = m.group(1), re.sub(r"//.*|@.*|/\*.*?\*/", "", m.group(2)).strip()
        if cmd in ("endif", "endc"):
            pilha.pop()
            continue
        if cmd == "ifdef":
            vale = cond in ligados
        elif cmd == "ifndef":
            vale = cond not in ligados
        elif cmd == "else":
            vale = True
        else:
            expr = re.sub(r"defined\s*\(?\s*(\w+)\s*\)?", r"\1", cond).replace("&&", " and ").replace("||", " or ").replace("!", " not ").replace("not =", "!=")
            expr = re.sub(r"\b(?!and\b|or\b|not\b)([A-Za-z_]\w*)\b", lambda k: str(k.group(1) in ligados), expr)
            vale = bool(eval(expr, {"__builtins__": {}}))  # só True, False, números e operadores
        if cmd in ("if", "ifdef", "ifndef"):
            pilha.append((vale, vale))
        else:
            _, ja = pilha.pop()
            pilha.append((vale and not ja, ja or vale))
    assert not pilha
    return "\n".join(saida) + "\n"


def nomes(t):
    """TMs, trechos subaquáticos e comentários de endereço."""
    t = re.sub(r"\bITEM_([TH]M)\d\d_(\w+)", r"ITEM_\1_\2", t)
    t = re.sub(r"\b(ITEM_TM|TM22)_SOLARBEAM\b", r"\1_SOLAR_BEAM", t)  # o golpe se chama MOVE_SOLAR_BEAM
    t = re.sub(r"\bMAP_(UNDERWATER[1-4])\b", lambda m: "MAP_" + SUB[m.group(1)], t)
    t = re.sub(r"[ \t]+@ [0-9A-F]{6,8}\b.*$", "", t, flags=re.M)
    return t


def converter(define):
    saida = DESTINO / define.lower()
    shutil.rmtree(saida, ignore_errors=True)

    # nomes que valem uma coisa em cada versão: ITEM_RED_OR_BLUE_ORB, SPECIES_GROUDON_OR_KYOGRE...
    dupla = dict(re.findall(r"\.set (\w+_OR_\w+), (\w+)", escolher((RUBY / "constants/version.inc").read_text(encoding="utf8"), define)))
    assert len(dupla) >= 3, dupla

    def ler(rel):
        t = nomes(escolher((RUBY / rel).read_text(encoding="utf8", errors="replace"), define))
        return re.sub(r"\b(ITEM|SPECIES)_\w+_OR_\w+", lambda m: dupla.get(m.group(0), m.group(0)), t)

    def gravar(rel, t):
        p = saida / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf8", newline="\n")

    # ------------------------------------------------ mapas, blocos e scripts
    for pasta in ("data/tilesets", "data/layouts", "graphics/pokemon"):
        shutil.copytree(RUBY / pasta, saida / pasta, ignore=shutil.ignore_patterns("anim", "back*", "footprint*"))
    for pasta in ("graphics/items",):
        shutil.copytree(EMERALD / pasta, saida / pasta)
    for rel in ("src/data/item_icon_table.h", "src/data/graphics/items.h"):
        gravar(rel, (EMERALD / rel).read_text(encoding="utf8"))
    maior = 0
    for p in sorted((RUBY / "data/maps").glob("*/map.json")):
        m = json.loads(nomes(p.read_text(encoding="utf8")))
        m["name"] = NOME_SUB.get(m["name"], m["name"])
        for i, o in enumerate(m.get("object_events", []), 1):
            o["local_id"] = str(i)
            if o["graphics_id"] == "OBJ_EVENT_GFX_BERRY_TREE":
                o["trainer_sight_or_berry_tree_id"] = f"BERRY_TREE_{o['trainer_sight_or_berry_tree_id']}"
                maior += 1
        gravar(f"data/maps/{m['name']}/map.json", json.dumps(m, indent=1))
        s = p.parent / "scripts.inc"
        if s.exists():
            t = ler(s.relative_to(RUBY))
            if p.parent.name in TROCAS:
                n = TROCAS[p.parent.name]
                assert re.search(rf"setvar VAR_0x8008, {n}\n", t), p
                t = re.sub(rf"setvar VAR_0x8008, {n}\n", f"setvar VAR_0x8008, INGAME_TRADE_{n}\n", t)
            gravar(f"data/maps/{m['name']}/scripts.inc", t)
    assert maior
    for p in (RUBY / "data/scripts").glob("*.inc"):
        if p.name != "debug.inc":
            gravar(f"data/scripts/{p.name}", ler(p.relative_to(RUBY)))
    gravar("data/scripts/new_game.inc", re.sub(r"setberrytree (\d+)", r"setberrytree BERRY_TREE_\1", ler("data/scripts/new_game.inc")))
    gravar("data/scripts/item_ball_scripts.inc", ler("data/item_ball_scripts.inc"))
    gravar("data/event_scripts.s", ler("data/event_scripts.s"))

    # o Ruby redesenha a pedra de Lilycove ao abrir o mapa: a entrada do esconderijo fica em outra posição
    if define == "RUBY":
        rotulos = dict(re.findall(r"#define (METATILE_\w+)\s+(0x\w+)", ler("include/constants/metatile_labels.h")))
        corpo = ler("data/maps/LilycoveCity/scripts.inc").split("LilycoveCity_OnLoad::")[1].split("\tcall_if")[0]
        l = next(x for x in json.loads(ler("data/layouts/layouts.json"))["layouts"] if x.get("id") == "LAYOUT_LILYCOVE_CITY")
        arq = saida / l["blockdata_filepath"]
        b = bytearray(arq.read_bytes())
        trocas = re.findall(r"setmetatile (\d+), (\d+), (\w+), ([01])", corpo)
        assert len(trocas) == 12
        for x, y, nome, solido in trocas:
            i = (int(y) * l["width"] + int(x)) * 2
            v = struct.unpack_from("<H", b, i)[0]
            struct.pack_into("<H", b, i, v & 0xF000 | int(solido) * 0xC00 | int(rotulos[nome], 16))
        arq.write_bytes(b)

    mb = ler("include/constants/metatile_behaviors.h")
    terrenos = re.findall(r"#define (MB_\w+)\s+0x", mb)
    for a, b in TERRENOS.items():
        mb = re.sub(rf"\b{a}\b", b, mb)
    gravar("include/constants/metatile_behaviors.h", mb)
    tab = re.findall(r"TILE_ATTRIBUTES\((\w+), (\w+), (\w+)\)", ler("src/metatile_behavior.c").split("sTileBitAttributes[] =")[1].split("};")[0])
    assert len(tab) >= 240
    gravar("src/metatile_behavior.c", "".join(f"[{TERRENOS.get(n, n)}] = {t[1]},\n" for n, t in zip(terrenos, tab)))

    sec = ler("src/data/region_map/region_map_sections.json").replace("{NAME_END}", "")
    gravar("src/data/region_map/region_map_sections.json", sec)
    enc = json.loads(ler("src/data/wild_encounters.json"))
    for g in enc["wild_encounter_groups"]:
        g["encounters"] = [e for e in g["encounters"] if e.get("base_label", "").endswith("_" + define.capitalize())]
    gravar("src/data/wild_encounters.json", json.dumps(enc, indent=1))

    # ------------------------------------------------ constantes
    esp = ler("include/constants/species.h")
    gravar("include/constants/species.h", esp)

    def lista(prefixo, ate):
        n = {int(v): k for k, v in re.findall(rf"#define {prefixo}_DEX_(\w+)\s+(\d+)", esp) if int(v) <= ate}
        assert sorted(n)[-1] == ate and len(n) >= ate, prefixo
        return "\n".join(f"    {prefixo}_DEX_{n[i]}," for i in range(1, ate + 1))
    gravar("include/constants/pokedex.h", f"enum\n{{\n    NATIONAL_DEX_NONE,\n{lista('NATIONAL', 386)}\n}};\nenum\n{{\n    HOENN_DEX_NONE,\n{lista('HOENN', 202)}\n    // End of Hoenn Dex\n}};\n")
    gravar("include/constants/pokemon.h", re.sub(r"(#define TYPE_\w+\s+)(0x\w+)", lambda m: m.group(1) + str(int(m.group(2), 16)), ler("include/constants/pokemon.h")))
    itens_h = (RUBY / "include/constants/items.h").read_text(encoding="utf8").replace("SOLARBEAM", "SOLAR_BEAM")
    maq = re.findall(r"#define ITEM_([TH]M)(\d\d)_(\w+)", itens_h)
    gravar("include/constants/tms_hms.h", "".join(f"#define FOREACH_{k}(F) \\\n" + " \\\n".join(f"    F({n})" for a, _, n in maq if a == k) + "\n" for k in ("TM", "HM")) + "#define FIM\n")
    assert [int(n) for a, n, _ in maq if a == "TM"] == list(range(1, 51))

    # ------------------------------------------------ itens
    num = {f"ITEM_{a}_{n}": f"ITEM_{a}{i}" for a, i, n in maq}
    blocos = []
    for corpo in re.findall(r"\n    \{\n(.*?)\n    \},", ler("src/data/items_en.h"), re.S):
        iid = re.search(r"\.itemId = (\w+)", corpo).group(1)
        if iid != "ITEM_NONE":
            blocos.append(f"\n    [{iid}] =\n    {{\n" + re.sub(r"\.itemId = \w+", f".itemId = {num.get(iid, iid)}", corpo) + "\n    },")
    gravar("src/data/items.h", "{" + "".join(blocos) + "\n};\n")
    gravar("src/data/text/item_descriptions.h", ler("src/data/item_descriptions_en.h"))

    # ------------------------------------------------ golpes
    corpos = re.findall(r"\n    \[(MOVE_\w+)\] = \{\n(.*?)\n    \},", ler("src/data/battle_moves.c"), re.S)
    gravar("src/data/battle_moves.h", "{" + "".join(f"\n    [{m}] =\n    {{\n{c}\n    }}," for m, c in corpos) + "\n};\n")
    ordem = [m for m, _ in corpos if m != "MOVE_NONE"]
    gravar("src/data/text/move_names.h", ler("src/data/text/move_names_en.h"))
    desc = ler("src/data/text/move_descriptions_en.h")
    desc_txt, ponteiros = desc.split("gMoveDescriptions[] =")
    ponteiros = re.findall(r"(MoveDescription_\w+)", ponteiros)
    ids = {k: int(v) for k, v in re.findall(r"#define (MOVE_\w+)\s+(\d+)", (RUBY / "include/constants/moves.h").read_text(encoding="utf8"))}
    por_id = {v: k for k, v in ids.items()}
    assert len(ponteiros) == len(ordem) == 354, (len(ponteiros), len(ordem))
    gravar("src/data/text/move_descriptions.h", desc_txt.replace("MoveDescription_", "sMoveDescription_") + "\n" +
           "".join(f"    [{por_id[i]} - 1] = s{p},\n" for i, p in enumerate(ponteiros, 1)))

    # ------------------------------------------------ espécies
    gravar("src/data/text/species_names.h", ler("src/data/text/species_names_en.h"))
    fichas = []
    for sp, c in re.findall(r"\n    \[(SPECIES_\w+)\]\s*=\s*\n    \{\n(.*?)\n    \}", ler("src/data/pokemon/base_stats.h"), re.S):
        v = {k: x.strip() for k, x in re.findall(r"\.(\w+)\s*=\s*([^\n]*?),?\s*(?://.*)?(?:\n|$)", c)}
        fichas.append(f"\n    [{sp}] =\n    {{\n" + "".join(f"        .{k} = {v[k]},\n" for k in ("baseHP", "baseAttack", "baseDefense", "baseSpeed", "baseSpAttack", "baseSpDefense", "catchRate", "genderRatio"))
                      + f"        .types = {{ {v['type1']}, {v['type2']} }},\n        .itemCommon = {v['item1']},\n        .itemRare = {v['item2']},\n"
                      + f"        .abilities = {{ {v['ability1']}, {v['ability2']} }},\n    }},")
    assert len(fichas) >= 386, len(fichas)
    gravar("src/data/pokemon/species_info.h", "{" + "".join(fichas) + "\n};\n")
    deo = next(f for f in fichas if "[SPECIES_DEOXYS]" in f)
    gravar("src/pokemon.c", "sDeoxysBaseStats[] =\n{\n" + "".join(f"    [STAT_{c}] = {re.search(rf'base{n} = (\d+)', deo).group(1)},\n" for c, n in
           (("HP", "HP"), ("ATK", "Attack"), ("DEF", "Defense"), ("SPEED", "Speed"), ("SPATK", "SpAttack"), ("SPDEF", "SpDefense"))) + "};\n")
    for a, b in (("normal_form", "normal"), ("normal_form_shiny", "shiny")):
        shutil.copy(RUBY / f"graphics/pokemon/castform/{a}.pal", saida / f"graphics/pokemon/castform/{b}.pal")
    for n in ("evolution.h", "egg_moves.h", "tmhm_learnsets.h"):
        gravar(f"src/data/pokemon/{n}", ler(f"src/data/pokemon/{n}"))
    gravar("src/data/pokemon/tutor_learnsets.h", "")
    gravar("src/data/pokemon/level_up_learnsets.h", re.sub(r"\bg(\w+LevelUpLearnset)", r"s\1", ler("src/data/pokemon/level_up_learnsets.h")))
    numero_sp = {int(n): s for s, n in re.findall(r"#define (SPECIES_\w+)\s+(\d+)\b", esp)}
    pont = re.findall(r"^\s*(?:\[(SPECIES_\w+)\]\s*=\s*)?g(\w+LevelUpLearnset),?\s*$", ler("src/data/pokemon/level_up_learnset_pointers.h"), re.M)
    gravar("src/data/pokemon/level_up_learnset_pointers.h", "".join(f"    [{s or numero_sp[i]}] = s{n},\n" for i, (s, n) in enumerate(pont)))
    hab_n = re.findall(r'\.string "([^"$]*)\$', ler("data/text/ability_names.inc"))
    t = ler("data/text/ability_descriptions.inc")
    hab_t = dict(re.findall(r'gAbilityDescription_(\w+):+\s*\n\s*\.string "([^"$]*)\$', t))
    hab_o = re.findall(r"\.4byte gAbilityDescription_(\w+)", t)
    hab_id = [k for k, _ in sorted(((k, int(v)) for k, v in re.findall(r"#define (ABILITY_\w+)\s+(\d+)", ler("include/constants/abilities.h"))), key=lambda x: x[1])]
    assert len(hab_n) == len(hab_o) == len(hab_id) == 78, (len(hab_n), len(hab_o), len(hab_id))
    gravar("src/data/text/abilities.h", "".join(f'static const u8 s{k}Description[] = _("{v}");\n' for k, v in hab_t.items())
           + "".join(f'    [{i}] = _("{n}"),\n' for i, n in zip(hab_id, hab_n)) + "".join(f"    [{i}] = s{o}Description,\n" for i, o in zip(hab_id, hab_o)))

    # ------------------------------------------------ regras soltas
    mult = {"5": "NOT_EFFECTIVE", "20": "SUPER_EFFECTIVE", "0": "NO_EFFECT"}
    efic = re.findall(r"\.byte\s+(TYPE_\w+),\s*(TYPE_\w+),\s*(\d+)", ler("data/type_effectiveness.inc"))
    assert len(efic) == 110, len(efic)
    gravar("src/battle_main.c", "gTypeEffectiveness[336] =\n{\n" + "".join(f"    {a}, {d}, TYPE_MUL_{mult[m]},\n" for a, d, m in efic) + "};\n")
    ini = re.search(r"sStarterMons\[\] = \{(.*?)\};", ler("src/starter_choose.c")).group(1)
    gravar("src/starter_choose.c", f"sStarterMon[STARTER_MON_COUNT] =\n{{\n    {ini}\n}};\n")
    a, b = re.search(r"gWildFeebasRoute119Data = \{(\d+), (\d+), SPECIES_FEEBAS\}", ler("src/wild_encounter.c")).groups()
    assert "Random() % 100 > 49" in ler("src/wild_encounter.c")
    maximo = re.search(r"#define MAX_ENCOUNTER_RATE \d+", ler("src/wild_encounter.c")).group()
    gravar("src/wild_encounter.c", f"{maximo}\nsWildFeebas = {{{a}, {b}, SPECIES_FEEBAS}}\n")
    gravar("src/tv.c", re.sub(r"\.location = MAPSEC_ROUTE_(\d+)", r".location = MAP_NUM(MAP_ROUTE\1)", ler("src/tv.c")))
    tr = ler("src/trade.c").split("gIngameTrades[] = {")[1].split("\n};")[0]
    trocas = re.findall(r'_\("\w+"\),\s*(SPECIES_\w+),.*?_\("\w+"\), \w+, \d+,\s*(SPECIES_\w+)', tr, re.S)
    assert len(trocas) == 3
    gravar("src/data/trade.h", "{\n" + "".join(f"    [INGAME_TRADE_{i}] =\n    {{\n        .species = {d},\n        .requestedSpecies = {p}\n    }},\n" for i, (d, p) in enumerate(trocas)) + "};\n")
    vaga = set(re.findall(r"#define ROAMER_SPECIES (SPECIES_\w+)", ler("include/constants/species.h")))
    assert len(vaga) == 1, vaga
    gravar("src/roamer.c", f"#define ROAMER_SPECIES {vaga.pop()}\n")
    print(define.lower(), "convertido:", len(list(saida.glob("data/maps/*"))), "mapas,", len(blocos), "itens,", len(fichas), "espécies")


if __name__ == "__main__":
    for d in ("RUBY", "SAPPHIRE"):
        converter(d)
