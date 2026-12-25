"""Leitura das decompilações de Game Boy, escritas em assembly (RGBDS)."""
import re


class Fonte:
    """Uma decompilação vista por uma das versões: resolve os trechos IF DEF(_RED) e tira os comentários."""

    def __init__(self, pasta, *definidos):
        self.pasta, self.definidos, self._lidos = pasta, set(definidos), {}

    def ler(self, rel):
        if rel not in self._lidos:
            self._lidos[rel] = self._resolver((self.pasta / rel).read_text(encoding="utf8"))
        return self._lidos[rel]

    def _resolver(self, texto):
        saida, pilha = [], []  # pilha: (esta parte vale, alguma parte já valeu)
        for l in texto.splitlines():
            l = re.sub(r"""^((?:[^;"]|"[^"]*")*);.*$""", r"\1", l).rstrip()
            m = re.match(r"\s*(IF|ELIF|ELSE|ENDC)\b\s*(.*)", l, re.I)
            if m:
                cmd, cond = m.group(1).upper(), m.group(2)
                if cmd == "ENDC":
                    pilha.pop()
                    continue
                versao = re.findall(r"(!?)\s*DEF\((_\w+)\)", cond)
                # condições que não falam da versão são contas internas das macros: vale o primeiro ramo
                vale = any((n in self.definidos) != bool(nao) for nao, n in versao) if versao else cmd == "IF"
                if cmd == "IF":
                    pilha.append((vale, vale))
                else:
                    _, ja = pilha.pop()
                    vale = not ja and (cmd == "ELSE" or vale)
                    pilha.append((vale, ja or vale))
            elif all(p[0] for p in pilha):
                saida.append(l)
        assert not pilha
        return re.sub(r"\\\n\s*", " ", "\n".join(saida)) + "\n"

    def rotulos(self, rel):
        """{rótulo global: corpo}, na ordem do arquivo."""
        partes = re.split(r"^(\w+)::?[ \t]*", self.ler(rel), flags=re.M)
        return dict(zip(partes[1::2], partes[2::2]))

    def macro(self, rel, nome):
        """Argumentos de cada uso de uma macro ou diretiva, em ordem."""
        return [separar(a) for a in re.findall(rf"^\s*{nome}[ \t]+(.+)$", self.ler(rel), re.M)]

    def constantes(self, rel, comando="const"):
        """Nomes declarados em sequência com const."""
        return re.findall(rf"^\s*{comando}\s+(\w+)", self.ler(rel), re.M)


def separar(argumentos):
    return [a.strip().strip('"') for a in re.findall(r'"[^"]*"|[^,]+', argumentos)]


def num(s):
    s = s.strip()
    return int(s[1:], 16) if s[0] == "$" else int(s[1:], 2) if s[0] == "%" else int(s)


def tela_cgb(r, g, b):
    """Cor de 5 bits como a tela do Game Boy Color mostrava: a mesma conta que os emuladores fazem (Gambatte)."""
    return (r * 13 + g * 2 + b) >> 1, (g * 3 + b) << 1, (r * 3 + g * 2 + b * 11) >> 1
