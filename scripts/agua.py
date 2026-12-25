"""Onde dá para pescar, nos jogos de Game Boy."""


def da_para_pescar(g):
    """Há um lago de verdade encostado em chão. Uma casa solta de água é enfeite."""
    visto, w = set(), g.w

    def viz(a):
        return [a + d for d in (-1, 1, -w, w) if 0 <= a + d < len(g.agua) and abs((a + d) % w - a % w) <= 1]

    for i, molhada in enumerate(g.agua):
        if not molhada or i in visto:
            continue
        lago, margem, fila = 0, False, [i]
        visto.add(i)
        while fila:
            a = fila.pop()
            lago += 1
            for b in viz(a):
                margem |= g.livre[b]
                if g.agua[b] and b not in visto:
                    visto.add(b)
                    fila.append(b)
        if margem and lago > 2:
            return True
    return False
