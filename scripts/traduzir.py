"""Passa para o português o que os jogos escrevem em inglês: descrições, salas, atributos e termos soltos nas frases.

Nomes de golpes, itens, habilidades, Pokémon e lugares ficam em inglês. As traduções estão em scripts/traducao/.
Os extratores chamam `traduzir` no fim. Pode rodar de novo sobre dados já traduzidos: nada muda.

Uso: python scripts/traduzir.py [jogo ...]    (sem jogo, passa por todos)
"""
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
GERACAO = {"red": 1, "blue": 1, "yellow": 1, "gold": 2, "silver": 2, "crystal": 2}
MARCAS = {1: (), 2: ("@2",), 3: ("@3",)}


def tabela(nome):
    linhas = (RAIZ / "scripts" / "traducao" / f"{nome}.txt").read_text(encoding="utf8").splitlines()
    pares = [l.split(" = ", 1) for l in linhas if l.strip() and not l.startswith("#")]
    t = {a.strip(): b.strip() for a, b in pares}
    assert len(t) == len(pares), f"{nome}.txt tem nome repetido"
    return t


GOLPES, ITENS, HABILIDADES, SALAS = (tabela(n) for n in ("golpes", "itens", "habilidades", "lugares"))

# ---------------------------------------------------------------- salas e andares
ANDAR = re.compile(r"\b(B?)(\d+)F\b")


def andar(m):
    return f"subsolo {m[2]}" if m[1] else f"{m[2]}º andar"


def maiuscula(s):
    return s[:1].upper() + s[1:]


def sala(s):
    """'Mart 2F' -> 'Loja, 2º andar'. O que não é sala conhecida volta igual."""
    s, mare, resto = s.partition(", maré ")
    chave = re.sub(r"\d+", "#", s)
    if chave in SALAS:
        t = SALAS[chave]
        for n in re.findall(r"\d+", s):
            t = t.replace("#", n, 1)
    elif m := ANDAR.search(s):
        antes, depois = sala(s[:m.start()].strip(" ,")), s[m.end():].strip()
        quarto = re.fullmatch(r"R?(\d+)R?", depois)
        depois = f"sala {quarto[1]}" if quarto else sala(depois)
        t = ", ".join(x for x in (antes, andar(m), depois[:1].lower() + depois[1:]) if x)
    elif m := re.fullmatch(r"(?:Professor )?(.+?)'s (House|Room)", s):
        t = f"{'Casa' if m[2] == 'House' else 'Sala'} de {m[1]}"
    else:
        return s + mare + resto
    return maiuscula(t) + mare + resto


def lugar(s):
    """'Route 5 (Gate 2F)' -> 'Route 5 (Portão, 2º andar)'."""
    return re.sub(r"\(([^()]+)\)", lambda m: f"({sala(m[1])})", s) if "(" in s else sala(s)


def caminho(s):
    """'Entre por Route 4: Mt. Moon (1F) → B1F. Fica ...': cada trecho é uma sala ou um lugar."""
    m = re.match(r"(Entre por )(.*?)(: )(.*?)(\. Fica .*)$", s, re.S)
    if m:
        s = m[1] + lugar(m[2]) + m[3] + " → ".join(lugar(p) for p in m[4].split(" → ")) + m[5]
    return re.sub(r"\(([^()]+)\)", lambda m: f"({sala(m[1])})", s)


# ---------------------------------------------------------------- termos soltos nas frases
TIPOS = {"Fighting": "Lutador", "Flying": "Voador", "Poison": "Venenoso", "Ground": "Terrestre", "Rock": "Pedra", "Bug": "Inseto", "Ghost": "Fantasma", "Steel": "Aço",
         "Fire": "Fogo", "Water": "Água", "Grass": "Planta", "Electric": "Elétrico", "Psychic": "Psíquico", "Ice": "Gelo", "Dragon": "Dragão", "Dark": "Sombrio"}
TERMOS = [
    (r"\b(tipos?|Normal ou|Normal e) (" + "|".join(TIPOS) + r")\b", lambda m: f"{m[1]} {TIPOS[m[2]]}"),
    (r"\b(Attack|Defense|Speed) Forme\b", r"Forma \1"), (r"\bmaior que Attack\b", "maior que o Ataque"), (r"\bao Room 1\b", "à sala 1"), (r"\bJoyful Game Corner\b", "salão de jogos"),
    (r"\bdois Rockets\b", "dois membros da Equipe Rocket"), (r"\b(Room \d), que já está aberto\b", r"\1, que já está aberta"), (r"\bpelo Day Care\b", "pela creche"),
    (r"\b([Dd]|[Nn])o Day Care\b", r"\1a creche"), (r"\b([Aa])o Day Care\b", r"à creche"), (r"\bo Day Care\b", "a creche"), (r"\bDay Care\b", "Creche"),
    (r"\b([DdNn])o National Dex\b", r"\1a Pokédex Nacional"), (r"\bao National Dex\b", "à Pokédex Nacional"), (r"\bo National Dex\b", "a Pokédex Nacional"), (r"\bNational Dex\b", "Pokédex Nacional"),
    (r"\b([DdNn])o Team (Aqua|Magma|Rocket)\b", r"\1a Equipe \2"), (r"\bpelo Team (Aqua|Magma|Rocket)\b", r"pela Equipe \1"), (r"\bao Team (Aqua|Magma|Rocket)\b", r"à Equipe \1"),
    (r"\bo Team (Aqua|Magma|Rocket)\b", r"a Equipe \1"), (r"\bO Team (Aqua|Magma|Rocket)\b", r"A Equipe \1"), (r"\bTeam (Aqua|Magma|Rocket)\b", r"Equipe \1"),
    (r"\bdos Rockets\b", "da Equipe Rocket"), (r"\bVença o Rocket\b", "Vença o membro da Equipe Rocket"),
    (r"\bElite Four\b", "Elite dos Quatro"), (r"\b(?!Every )(\w+) Badge\b", r"Insígnia \1"), (r"\b([Pp])ós-game\b", r"\1ós-jogo"),
    (r"\bBug-Catching Contest\b", "Concurso de Captura de Insetos"), (r"\bTime Capsule\b", "Cápsula do Tempo"), (r"\bPokémon Centers\b", "Centros Pokémon"), (r"\bPokémon Center\b", "Centro Pokémon"),
    (r"\b([DdNn])o Poké Mart\b", r"\1a loja"), (r"\bPoké Mart\b", "loja"), (r"\bGame Corner\b", "salão de jogos"),
    (r"\b(Dept|Department) Store\b", "loja de departamentos"), (r"\bBattle Points\b", "pontos de batalha"), (r"\bTrainer ID\b", "número de treinador (ID)"),
    (r"\bCaptain Stern\b", "Capitão Stern"), (r"\bKarate Master\b", "Mestre de Caratê"), (r"\bKimono Girls\b", "garotas de quimono"), (r"\bSage Li\b", "Sábio Li"),
    (r"\bWarden de Fuchsia City\b", "diretor da Safari Zone, em Fuchsia City,"), (r"\bWarden\b", "diretor da Safari Zone"), (r"\bTrick Master\b", "Mestre dos Truques"),
    (r"\bRoom (\d+) Key\b", r"Rm. \1 Key"), (r"\bNo Room (\d+)\b", r"Na sala \1"), (r"\bno Room (\d+)\b", r"na sala \1"),
    (r"\bOs Rooms 3 e 5 estão abertos\. Os outros pedem\b", "As salas 3 e 5 estão abertas. As outras pedem"), (r"\bCaptain's Office\b", "escritório do capitão"),
    (r"\bBike Shop\b", "loja de bicicletas"), (r"\bberry\b", "fruta"), (r"\bberries\b", "frutas"), (r"\bDragon Shrine\b", "Santuário do Dragão"), (r"\bSpace Center\b", "centro espacial"),
    (r"\bSeagallop Ferry\b", "balsa Seagallop"), (r"\bLucky Number Show\b", "Programa do Número da Sorte"), (r"\bpé de berry\b", "pé de fruta"),
    (r"\bcom Cool em\b", "com Estilo em"), (r"\bcom Cute em\b", "com Fofura em"), (r"\bcom Smart em\b", "com Inteligência em"), (r"\bcom Tough em\b", "com Força em"), (r"\bBeauty\b", "Beleza"),
    (r"\bMaster Rank\b", "de nível Master"), (r"\bmaior, menor ou igual ao Defense\b", "maior, menor ou igual à Defesa"), (r"\bao Defense\b", "à Defesa"), (r"\bigual a Defense\b", "igual à Defesa"),
    (r"\b(menor|maior) que Defense\b", r"\1 que a Defesa"), (r"\bAttack\b", "Ataque"), (r"\bDefense\b", "Defesa"), (r"\bSpeed\b", "Velocidade"), (r"\bSpecial\b", "Especial"),
    (r"\bnúmero de treinador \(ID\) \(ID\)", "número de treinador (ID)"),
]
TERMOS = [(re.compile(a), b) for a, b in TERMOS]


class Tradutor:
    def __init__(self, jogo, d):
        self.jogo, self.geracao, self.faltam = jogo, GERACAO.get(jogo, 3), set()
        nomes = {re.sub(r"^[TH]M\d+ ", "", v["nome"]) for v in [*d["golpes"].values(), *d["itens"].values()]}
        nomes = sorted((n for n in nomes if " " in n or "-" in n), key=len, reverse=True)
        self.nomes = re.compile(r"\b(?:" + "|".join(map(re.escape, nomes)) + r")\b")

    def frase(self, s):
        """Troca os termos em inglês, sem mexer nos nomes de golpes e itens ('X Attack', 'Iron Defense')."""
        guardados = []

        def guardar(m):
            guardados.append(m[0])
            return f"\0{len(guardados) - 1}\0"
        s = self.nomes.sub(guardar, s)
        for a, b in TERMOS:
            s = a.sub(b, s)
        s = ANDAR.sub(andar, s)
        return re.sub("\0(\\d+)\0", lambda m: guardados[int(m[1])], s)

    def descricao(self, tab, nome, atual):
        marcas = {"emerald": ("@E",), "firered": ("@F",), "leafgreen": ("@F",)}.get(self.jogo, ()) + MARCAS[self.geracao]
        for m in (*marcas, ""):
            if nome + m in tab:
                return self.frase(tab[nome + m])
        if self.geracao > 1:
            self.faltam.add(nome)
        return self.frase(atual)

    def item(self, i, golpes):
        i["nome"] = i["nome"].replace("{Pokeblock}", "Pokéblock")
        if m := re.fullmatch(r"([TH]M\d+) (.+)", i["nome"]):
            i["descricao"] = f"Ensina {m[2]}. {golpes[m[2]]}"
        elif self.geracao == 1:
            i["descricao"] = self.frase(i["descricao"])
        else:
            i["descricao"] = self.descricao(ITENS, i["nome"], i["descricao"])
        for o in i["onde"]:
            o["local"], o["como"] = lugar(o["local"]) if o["mapa"] else o["local"], self.frase(o["como"])

    def notas(self, x):
        if isinstance(x, dict):
            return {self.frase(k) if " Badge" in k else k: self.notas(v) for k, v in x.items()}
        if isinstance(x, list):
            return [self.notas(v) for v in x]
        return x if not isinstance(x, str) or re.match(r"(\^|[A-Z]+_[A-Z0-9_]+$)", x) else self.frase(caminho(x))


def traduzir(pasta):
    """Traduz os cinco arquivos de um jogo. Devolve os nomes que ficaram sem tradução."""
    d = {n: json.loads((pasta / f"{n}.json").read_text(encoding="utf8")) for n in ("golpes", "itens", "pokemon", "mapas", "notas")}
    t = Tradutor(pasta.name, d)
    for g in d["golpes"].values():
        g["descricao"] = t.descricao(GOLPES, g["nome"], g["descricao"]) if t.geracao > 1 else t.frase(g["descricao"])
    # golpes de máquina que nenhum Pokémon do jogo aprende não estão em golpes.json
    golpes = {n: t.descricao(GOLPES, n, "") for n in {k.split("@")[0] for k in GOLPES}} if t.geracao > 1 else {}
    golpes |= {g["nome"]: g["descricao"] for g in d["golpes"].values()}
    for i in d["itens"].values():
        t.item(i, golpes)
    for p in d["pokemon"]["lista"]:
        for h in p["habilidades"]:
            h["descricao"] = t.descricao(HABILIDADES, h["nome"], h["descricao"])
        for l in p["locais"]:
            l["local"], l["metodo"] = lugar(l["local"]), t.frase(l["metodo"])
        for f in p["fixos"]:
            f["local"] = lugar(f["local"])
        for x in p.get("trazer") or []:
            x["locais"] = [t.frase(lugar(l)) for l in x["locais"]]
        p["captura"]["cuidados"] = [t.frase(c) for c in p["captura"]["cuidados"]]
    for p in [*d["pokemon"]["lista"], *d["pokemon"]["parentes"]]:
        for e in p["evolui"]:
            e["como"] = t.frase(e["como"])
    for m in d["mapas"]["mapas"]:
        m["nome"], m["curto"] = lugar(m["nome"]), lugar(m["curto"])
        m["aviso"] = m["aviso"] and t.frase(caminho(m["aviso"]))
        for e in m["encontros"]:
            e["metodo"] = t.frase(e["metodo"])
        for k in m["marcadores"]:
            k["caminho"] = k["caminho"] and t.frase(caminho(k["caminho"]))
            k["precisa"], k["ou"] = [t.frase(x) for x in k["precisa"]], t.notas(k["ou"])
    for c in d["mapas"]["cenas"]:
        c["nome"] = lugar(c["nome"])
    if d["mapas"]["jogo"]["dayCare"]:
        d["mapas"]["jogo"]["dayCare"] = d["mapas"]["jogo"]["dayCare"].removeprefix("Day Care, ")
    d["notas"] = t.notas(d["notas"])
    for n, x in d.items():
        arq = pasta / f"{n}.json"
        antes = arq.read_bytes()
        recuo = 2 if re.match(rb'\{\r?\n  "', antes) else 1  # notas.json é escrito à mão
        depois = json.dumps(x, ensure_ascii=False, indent=recuo)
        if json.loads(antes) != x:
            arq.write_bytes(depois.replace("\n", "\r\n").encode() if b"\r\n" in antes else depois.encode())
    return t.faltam


if __name__ == "__main__":
    dados = RAIZ / "dados"
    faltam = set()
    for j in sys.argv[1:] or [p.parent.name for p in sorted(dados.glob("*/golpes.json"))]:
        faltam |= traduzir(dados / j)
    print("sem tradução:", sorted(faltam) or "nada")
