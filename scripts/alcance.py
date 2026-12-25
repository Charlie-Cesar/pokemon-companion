"""Descobre quais habilidades são obrigatórias para alcançar cada casa, comparando caminhadas pelo jogo inteiro."""
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

from comum import J

HABILIDADES = J.HABILIDADES


CEDO = getattr(J, "SO_O_MAIS_CEDO", False)  # jogo com muitas chaves de história: vale o jeito que dá para fazer primeiro


def antes(habs):
    """As habilidades dadas e tudo que se consegue obrigatoriamente antes delas."""
    saida, fila = set(habs), list(habs)
    while fila:
        novas = set(J.PRECEDE.get(fila.pop(), ())) - saida
        saida |= novas
        fila += novas
    return saida


def sem_repetir(obrig):
    """Tira chaves e passes que outro item da lista já garante. Golpes ficam: são usados no caminho."""
    return [h for h in obrig if h not in J.IMPLICITAS or not any(h in antes([o]) for o in obrig if o != h)]


class Alcance:
    """O que falta para chegar a uma casa: habilidades obrigatórias e, se houver, as alternativas."""
    andar = mapa = balcao = None  # funções de cada motor: Game Boy Advance em mundo.py, Game Boy em mundo_gb.py
    mare = {}

    def __init__(self):
        self._grupos, self._pais, self._primeiro = {}, {}, {}
        grupos = [frozenset(HABILIDADES)] + [frozenset(set(HABILIDADES) - {h}) for h in HABILIDADES]
        with ProcessPoolExecutor(4) as ex:  # uma volta pelo jogo inteiro para cada habilidade que falta
            self._grupos.update(zip(grupos, ex.map(self.andar, grupos)))
        self.tudo = self.com(HABILIDADES)
        self.sem = {h: self.com(set(HABILIDADES) - {h}) for h in HABILIDADES}
        self.sem_nem_depois = {h: self.com({k for k in HABILIDADES if k != h and h not in antes([k])}) for h in HABILIDADES} if CEDO else {}
        self.entrada = {}

    def com(self, habs):
        k = frozenset(habs)
        if k not in self._grupos:
            self._grupos[k] = self.andar(k)
        return self._grupos[k]

    def rota(self, habs, mid, x, y):
        """Mapas atravessados, na ordem, no caminho mais curto."""
        k = frozenset(habs)
        if k not in self._pais:
            self._pais[k] = {}
            self.andar(k, pais=self._pais[k])
            self._primeiro[k] = {}
            for e in self._pais[k]:
                self._primeiro[k].setdefault(e[0], []).append(e)
        for m in (mid, self.mare.get(mid)):
            for e in self._primeiro[k].get(m, ()):
                if x is None or self._perto1({m: {e[1]}}, m, x, y):
                    rota = [e[0]]
                    while e:
                        if e[0] != rota[-1]:
                            rota.append(e[0])
                        e = self._pais[k][e]
                    return rota[::-1]
        raise ValueError((mid, x, y, habs))

    def _perto(self, onde, mid, x, y):
        if any(m in onde and self._perto1(onde, m, x, y) for m in (mid, self.mare.get(mid))):
            return True
        return False

    @classmethod
    def _perto1(cls, onde, mid, x, y):
        g, casas = cls.mapa(mid), onde[mid]
        if x is None:
            return bool(casas)
        if y * g.w + x in casas:
            return True
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < g.w and 0 <= ny < g.h):
                continue
            if ny * g.w + nx in casas:
                return True
            if cls.balcao(g, ny * g.w + nx) and 0 <= nx + dx < g.w and 0 <= ny + dy < g.h and (ny + dy) * g.w + nx + dx in casas:
                return True
        return False

    def precisa(self, mid, x=None, y=None):
        """(obrigatórias, [alternativas], exato). exato=False: sem caminho até a casa; vale a entrada do mapa."""
        if not self._perto(self.tudo, mid, x, y):
            return (*self.precisa(mid)[:2], False) if x is not None and self._perto(self.tudo, mid, None, None) else ([], [], False)
        obrig = [h for h in HABILIDADES if not self._perto(self.sem[h], mid, x, y)]
        if CEDO:  # o que falta por si só, mais a última chave de história antes dele
            chaves = [h for h in HABILIDADES if not self._perto(self.sem_nem_depois[h], mid, x, y)]
            if not self._perto(self.com(chaves), mid, x, y):
                chaves = set(HABILIDADES)  # há mais de um caminho: fica o que se abre primeiro na história
                for h in reversed(HABILIDADES):
                    if not any(k != h and h in antes([k]) for k in chaves) and self._perto(self.com(chaves - {h}), mid, x, y):
                        chaves.remove(h)
                obrig = [h for h in chaves if not self._perto(self.com(chaves - {h}), mid, x, y)]
            return sem_repetir([h for h in HABILIDADES if h in obrig or h in chaves and not any(k != h and h in antes([k]) for k in chaves)]), [], True
        if self._perto(self.com(obrig), mid, x, y):
            return sem_repetir(obrig), [], True
        outras = [h for h in HABILIDADES if h not in obrig]
        for n in (1, 2, 3):
            alt = [list(c) for c in combinations(outras, n) if self._perto(self.com([*obrig, *c]), mid, x, y)]
            # quem só se consegue depois de outra alternativa não é um caminho de verdade
            alt = [a for a in alt if not any(b != a and set(b) <= antes(a) for b in alt)]
            if len(alt) == 1:
                return sem_repetir([h for h in HABILIDADES if h in obrig + alt[0]]), [], True
            if alt:
                return sem_repetir(obrig), alt, True
        raise ValueError((mid, x, y))
