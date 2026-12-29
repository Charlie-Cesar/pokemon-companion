// app/web/js/pokemon.js

import { encher, surgir } from "./animar.js";
import { nota, salvarNota } from "./estado.js";
import { botoesMarca, soOvo, tagFase, tagVersoes, visiveis } from "./pokedex.js";
import { FASES, h, juntar, niveis, nomeTipo, numero, pct, tipoTag, corTipos } from "./util.js";

const STATS = [["HP", "HP"], ["Attack", "Ataque"], ["Defense", "Defesa"], ["SpAttack", "Ataque Esp."], ["SpDefense", "Defesa Esp."], ["Special", "Especial"], ["Speed", "Velocidade"]];
const quadro = (titulo, ...c) => h("section", { class: "quadro" }, h("h2", {}, titulo), ...c);
const icone = (jogo, item) => h("img", { class: "icone-item", src: `${jogo.img}itens/${jogo.itens[item].img}.png`, alt: "", width: 24, height: 24 });

const botaoMapa = (jogo, mapa, foco) => h("a", { class: "botao pequeno", href: `#/${jogo.id}/mapa/${mapa}/${foco}` }, "Ver no mapa");
const selo = (fase) => (fase === "historia" ? null : h("span", { class: `selo ${fase}` }, FASES[fase]));

function linhaEvolutiva(jogo, atual) {
  const no = (id) => {
    const p = jogo.arvore[id];
    const naLista = jogo.porId[id]; // quem não está na lista do jogo não tem página
    const forma = h(naLista ? "a" : "span", naLista ? { class: "forma", href: `#/${jogo.id}/pokemon/${id}`, "aria-current": id === atual.id ? "page" : null } : { class: "forma sem-pagina", title: `Não faz parte da lista do ${jogo.versao}` },
      h("img", { src: `${jogo.img}pokemon/${p.img}_normal.png`, alt: "", width: 64, height: 64 }), p.nome);
    if (!p.evolui.length) return [forma];
    return [forma, h("ul", { class: "ramos" }, p.evolui.map((e) => h("li", {},
      h("span", { class: "como" }, h("span", {}, e.item ? icone(jogo, e.item) : null, e.como)), no(e.para))))];
  };
  const base = atual.familia[0];
  return h("div", { class: jogo.arvore[base].evolui.length > 2 ? "arvore muitos" : "arvore" }, no(base));
}

function ondeItem(jogo, id) {
  const it = jogo.itens[id];
  const lugar = (o) => h("li", {}, o.mapa ? h("a", { href: `#/${jogo.id}/mapa/${o.mapa}/${o.marcador ?? ""}` }, o.local) : h("a", { href: `#/${jogo.id}/pokemon/${o.especie}` }, o.local), o.como ? `, ${o.como}` : null);
  const lista = it.onde.map(lugar);
  return h("li", { class: "onde-item" }, icone(jogo, id), h("div", {}, h("b", {}, it.nome), lista.length ? ". Onde achar:" : " não aparece neste jogo.", h("ul", { class: "cuidados" }, lista.slice(0, 5)),
    lista.length > 5 ? h("details", {}, h("summary", {}, `Mais ${lista.length - 5}`), h("ul", { class: "cuidados" }, lista.slice(5))) : null,
    jogo.notas.itens[id] ? h("p", {}, jogo.notas.itens[id]) : null));
}

const FIXO = {
  Inicial: (f) => `Escolha no começo do jogo, em ${f.local}, no Nv. ${f.nivel}.`,
  Presente: (f) => `Você recebe em ${f.local}, no Nv. ${f.nivel}.`,
  Ovo: (f) => `Você recebe um ovo em ${f.local}.`,
  "Batalha única": (f, n) => `${n > 1 ? `São ${n} em` : "Fica em"} ${f.local}, no Nv. ${f.nivel}.`,
  Errante: (f) => `Fica ${f.local[0].toLowerCase()}${f.local.slice(1)}, no Nv. ${f.nivel}.`,
  "Troca com NPC": (f) => `Em ${f.local}, entregue um ${f.pedeNome}.`,
};

function comoObter(jogo, p) {
  const n = jogo.notas.pokemon[p.id] ?? {};
  const historia = p.locais.filter((l) => !l.posGame);
  const campanha = historia.length ? historia : p.locais;
  const ant = jogo.porId[p.anterior];
  const passos = [];
  if (p.fase === "fora") {
    const porEsp = Map.groupBy(p.trazer, (t) => t.nome);
    for (const [nome, l] of porEsp) passos.push(h("li", {}, h("b", {}, `Traga ${nome} por troca. `), l.map((t) => `No ${t.versao}: ${t.locais.join(", ")}. `)));
    if (!p.trazer.length) passos.push(h("li", {}, `Não aparece em ${juntar(jogo.versoes, " nem ")}. Precisa vir por troca de quem recebeu um em evento.`));
  }
  for (const [chave, l] of Map.groupBy(p.fixos, (f) => `${f.forma} ${f.mapa}`)) {
    const f = l[0];
    const nota = jogo.notas.marcadores[f.marcador]?.replace(/ ?(Se você derrotar, ele não volta|Encontro único: ele some).*$/, ""); // já está no aviso do topo
    passos.push(h("li", {}, h("b", {}, `${f.forma}. `), FIXO[f.forma](f, l.length), nota && !chave.startsWith("Troca") ? ` ${nota}` : "", " ", selo(f.fase), " ", f.mapa ? botaoMapa(jogo, f.mapa, f.marcador) : null));
  }
  if (campanha.length) {
    const melhor = campanha[0];
    const cedo = campanha.reduce((a, b) => (b.min < a.min ? b : a));
    passos.push(h("li", {}, h("b", {}, "Captura. "), `O melhor lugar é ${melhor.local}: ${melhor.metodo}, ${pct(melhor.chance)} de chance${melhor.pedras ? ` nas pedras com Pokémon, que são cerca de ${pct(melhor.pedras)}` : ""}${melhor.quando ? ` (${melhor.quando})` : ""}, ${niveis(melhor)}. `, melhor.posGame ? selo("posgame") : null,
      cedo.min < melhor.min ? ` Em nível mais baixo: ${cedo.local} (${cedo.metodo}, ${pct(cedo.chance)}, ${niveis(cedo)}).` : ""));
  }
  if (ant) {
    const e = ant.evolui.find((x) => x.para === p.id);
    passos.push(h("li", {}, h("b", {}, "Evolução. "), "A partir de ", h("a", { href: `#/${jogo.id}/pokemon/${ant.id}` }, ant.nome), `: ${e.como}.`));
    if (e.item) passos.push(ondeItem(jogo, e.item));
  }
  if (soOvo(p) && !n.passos) {
    const pais = p.familia.slice(1).map((id) => jogo.arvore[id].nome).join(" ou ");
    passos.push(h("li", {}, h("b", {}, "Ovo. "), `Deixe na creche de ${jogo.dayCare} um casal compatível com uma fêmea de ${pais}, ou ${pais} com um Ditto. Pegue o ovo com o homem da creche e ande até chocar.`));
  }
  for (const t of n.passos ?? []) passos.push(h("li", {}, t));
  for (const i of n.itens ?? []) passos.push(ondeItem(jogo, i));

  const melhor = campanha[0];
  const linhas = p.locais.map((l) => h("tr", { class: l === melhor ? "melhor" : null },
    h("td", {}, l.local, l === melhor ? h("span", { class: "selo" }, "Melhor lugar") : null, l.posGame ? selo("posgame") : null),
    h("td", {}, l.metodo, l.quando ? h("small", { class: "quando" }, l.quando) : null, l.pedras ? h("small", { class: "quando" }, `só ${pct(l.pedras)} das pedras têm Pokémon`) : null), h("td", { class: "n" }, pct(l.chance)), h("td", { class: "n" }, niveis(l)), h("td", {}, botaoMapa(jogo, l.mapa, p.id))));
  const tabela = (ls) => h("div", { class: "rolavel" }, h("table", {},
    h("thead", {}, h("tr", {}, ["Local", "Método", "Chance", "Nível", ""].map((t) => h("th", {}, t)))), h("tbody", {}, ls)));
  return quadro(`Como obter no ${jogo.versao}`, h("ul", { class: "passos" }, passos),
    linhas.length ? tabela(linhas.slice(0, 8)) : null,
    linhas.length > 8 ? h("details", {}, h("summary", {}, `Ver os outros ${linhas.length - 8} locais`), tabela(linhas.slice(8))) : null);
}

function captura(jogo, p) {
  const c = p.captura;
  const linhas = c.chances.map((x) => h("tr", {}, h("td", {}, x.bola), h("td", { class: "n" }, pct(x.cheio)), h("td", { class: "n" }, pct(x.um))));
  const net = c.chances.find((x) => x.bola === "Net Ball");
  const cuidados = [...c.cuidados];
  if (c.selvagem && !cuidados.length) cuidados.push("Não foge nem se derruba com os golpes que tem nos níveis em que aparece.");
  return quadro("Dicas de captura",
    c.selvagem ? null : h("p", {}, `Você não captura este em batalha no ${jogo.versao}. Os números valem só como referência.`),
    h("p", {}, "Taxa de captura ", h("b", {}, c.taxa), " de 255. Recomendada: ", h("b", {}, c.recomendada), net ? ", ou Net Ball se você tiver." : "."),
    h("table", { class: "compacta" }, h("thead", {}, h("tr", {}, h("th", {}, "Chance por bola"), h("th", {}, "HP cheio"), h("th", {}, "HP quase no fim"))), h("tbody", {}, linhas)),
    h("ul", { class: "cuidados" }, cuidados.map((t) => h("li", {}, t)), h("li", {}, c.status ?? "Dormindo ou congelado, a taxa dobra. Envenenado, queimado ou paralisado, sobe 50%.")));
}

/** Golpes que ignoram a tabela de tipos na hora do dano: valor fixo, nocaute direto ou dano sem tipo. */
const SEM_VANTAGEM = new Set(["COUNTER", "MIRROR_COAT", "BIDE", "DRAGON_RAGE", "SONICBOOM", "SONIC_BOOM", "SEISMIC_TOSS", "NIGHT_SHADE", "PSYWAVE", "SUPER_FANG", "ENDEAVOR",
  "FISSURE", "GUILLOTINE", "HORN_DRILL", "SHEER_COLD", "FUTURE_SIGHT", "DOOM_DESIRE", "BEAT_UP"].map((n) => `MOVE_${n}`));

/** O tipo tem algum golpe de ataque que este Pokémon aprende, contando o que vem das formas anteriores? */
function atacaCom(jogo, p, tipo) {
  for (let x = p; x; x = jogo.porId[x.anterior]) {
    const g = x.golpes;
    const ids = [...g.nivel.map(([, m]) => m), ...g.maquina.map(([, m]) => m), ...g.ovo, ...g.tutor];
    if (ids.some((m) => jogo.golpes[m].tipo === tipo && jogo.golpes[m].poder > 0 && !SEM_VANTAGEM.has(m))) return true;
  }
  return false;
}

function vantagens(jogo, p) {
  const dobra = (tipo) => Object.entries(jogo.eficacia[tipo]).filter(([, x]) => x === 2).map(([t]) => t);
  const comVantagem = p.tipos.filter((t) => dobra(t).length);
  const usados = comVantagem.filter((t) => atacaCom(jogo, p, t));
  const fortes = [...new Set(usados.flatMap(dobra))];
  const grupo = (v) => Object.entries(p.defesas).filter(([, x]) => x === v).map(([t]) => t);
  const linhas = [[4, "Fraqueza 4×"], [2, "Fraqueza 2×"], [0.5, "Resiste ½×"], [0.25, "Resiste ¼×"], [0, "Imune"]].map(([v, n]) => [n, grupo(v)]).filter(([, l]) => l.length);
  const levitar = p.habilidades.some((x) => x.nome === "Levitate");
  const dica = usados.length ? `Para bater forte, use golpes do tipo ${juntar(usados.map(nomeTipo), " ou ")}.`
    : comVantagem.length ? `${p.nome} não aprende golpe de ataque do próprio tipo que dê vantagem.` : null;
  return quadro("Vantagens e fraquezas",
    h("dl", { class: "defesas" }, h("dt", { class: "forte" }, "Forte contra"), h("dd", { class: "forte" }, fortes.length ? fortes.map(tipoTag) : "Nenhum tipo", dica ? h("small", {}, dica) : null),
      linhas.map(([n, l]) => [h("dt", {}, n), h("dd", {}, l.map(tipoTag))])),
    levitar ? h("p", {}, "Com Levitate, também é imune ao tipo Terrestre.") : null);
}

function golpes(jogo, p) {
  const g = p.golpes;
  const linha = (antes, id) => {
    const m = jogo.golpes[id];
    return h("tr", {}, antes === null ? null : h("td", { class: "n" }, antes), h("td", {}, h("b", {}, m.nome), h("small", {}, m.descricao)), h("td", {}, tipoTag(m.tipo)),
      h("td", {}, m.categoria), h("td", { class: "n" }, m.poder > 1 ? m.poder : "–"), h("td", { class: "n" }, m.precisao || "–"), h("td", { class: "n" }, m.pp));
  };
  const abas = [
    ["Por nível", "Nível", g.nivel.map(([n, m]) => linha(n, m))], ["TM e HM", "Máquina", g.maquina.map(([n, m]) => linha(n, m))],
    ...(jogo.geracao > 1 ? [["Golpes de ovo", null, g.ovo.map((m) => linha(null, m))], ["Tutor", null, g.tutor.map((m) => linha(null, m))]] : [])];
  const area = h("div", { class: "rolavel" });
  const botoes = h("div", { class: "chips", role: "group", "aria-label": "Tipo de golpe" });
  const abrir = (i) => {
    const [, col, linhas] = abas[i];
    botoes.replaceChildren(...abas.map(([n, , l], j) => h("button", { type: "button", "aria-pressed": String(i === j), onclick: () => { abrir(j); surgir(area.querySelectorAll("tbody tr"), { passo: 18, x: 14, y: 0 }); } }, n, h("small", {}, l.length))));
    area.replaceChildren(
      i === 2 && linhas.length && p.anterior ? h("p", {}, `São da forma que nasce do ovo (${jogo.arvore[p.familia[0]].nome}) e continuam depois de evoluir.`) : "",
      linhas.length ? h("table", { class: "golpes" }, h("thead", {}, h("tr", {}, [col, "Golpe", "Tipo", "Categoria", "Poder", "Precisão", "PP"].filter(Boolean).map((t) => h("th", {}, t)))), h("tbody", {}, linhas)) : h("p", { class: "vazio" }, "Nenhum."));
  };
  abrir(0);
  return quadro("Golpes", botoes, area);
}

export function telaPokemon(corpo, jogo, p) {
  const sprite = (v, n) => h("figure", {}, h("img", { src: `${jogo.img}pokemon/${p.img}_${v}.png`, alt: `${p.nome} ${n.toLowerCase()}`, width: 128, height: 128 }), h("figcaption", {}, n));
  const stats = STATS.filter(([k]) => k in p.stats); // a primeira geração tem um Special só
  const total = stats.reduce((s, [k]) => s + p.stats[k], 0);
  const lista = p.fase === "fora" ? jogo.pokemon : visiveis(jogo);
  const i = lista.indexOf(p);
  const viz = (d, t) => (lista[i + d] ? h("a", { href: `#/${jogo.id}/pokemon/${lista[i + d].id}` }, t(lista[i + d].nome)) : h("span"));
  const avisos = [...(jogo.notas.pokemon[p.id]?.avisos ?? [])];
  const versoes = jogo.versoes.filter((v) => v !== jogo.versao && !p.versoes.includes(v));
  if (p.fase === "fora" && p.versoes.length) avisos.unshift({ tipo: "atencao", texto: `Não dá para ter ${p.nome} só com o ${jogo.versao}. Traga por troca de ${p.versoes.join(" ou ")}.` });
  else if (p.fase === "troca") avisos.unshift({ tipo: "atencao", texto: "Só evolui por troca. Você precisa mandar para outro jogo e receber de volta." });
  else if (p.fase === "posgame") avisos.unshift({ tipo: "info", texto: "Só dá para ter depois da Elite dos Quatro." });
  if (p.fase !== "fora" && versoes.length) avisos.push({ tipo: "info", texto: `${versoes.join(" e ")} não ${versoes.length > 1 ? "têm" : "tem"} ${p.nome}. Quem joga ${versoes.join(" ou ")} só consegue por troca.` });
  const texto = h("textarea", { rows: 5, "aria-label": "Anotações", placeholder: "Escreva o que quiser. Salva sozinho.", maxLength: 20000 });
  texto.value = nota(jogo.id, p.id);
  const estado = h("small", { role: "status" });
  let relogio;
  const salvar = () => {
    clearTimeout(relogio);
    if (texto.value !== nota(jogo.id, p.id)) salvarNota(jogo.id, p.id, texto.value).then(() => { estado.textContent = "Salvo"; });
  };
  texto.addEventListener("input", () => { estado.textContent = "Salvando…"; clearTimeout(relogio); relogio = setTimeout(salvar, 500); });
  texto.addEventListener("blur", salvar);

  const evolui = jogo.arvore[p.familia[0]].evolui.length > 0;
  corpo.append(...[
    h("nav", { class: "vizinhos" }, viz(-1, (n) => `← ${n}`), h("a", { href: `#/${jogo.id}/pokedex` }, "Pokédex"), viz(1, (n) => `${n} →`)),
    h("section", { class: "quadro ficha", style: corTipos(p.tipos) },
      h("div", { class: "sprites" }, sprite("normal", "Normal"), jogo.geracao > 1 ? sprite("shiny", "Brilhante (shiny)") : null),
      h("div", { class: "dados" },
        h("p", { class: "numeros" }, `${p.regional ? `${jogo.regiao} ${numero(p.regional)}, ` : ""}Nacional ${numero(p.nacional)}`), h("h1", {}, p.nome),
        h("div", { class: "tipos" }, p.tipos.map(tipoTag), tagVersoes(jogo, p), tagFase(p)), botoesMarca(jogo, p),
        h("dl", { class: "habilidades" }, p.habilidades.map((x) => [h("dt", {}, x.nome), h("dd", {}, x.descricao)]))),
      h("div", { class: "stats" }, stats.map(([k, n]) => [h("span", {}, n), h("b", {}, p.stats[k]), h("div", { class: "stat" }, h("i", { style: { width: `${Math.min(100, p.stats[k] / 1.6)}%`, "--v": p.stats[k] } }))]),
        h("span", {}, "Total"), h("b", {}, total), h("span"))),
    ...avisos.map((a) => h("p", { class: `alerta ${a.tipo}` }, a.texto)),
    evolui ? h("section", { class: "quadro evolucao" }, h("h2", {}, "Linha evolutiva"), linhaEvolutiva(jogo, p)) : null,
    h("div", { class: "colunas" },
      h("div", {}, comoObter(jogo, p), golpes(jogo, p)),
      h("div", {}, evolui ? null : quadro("Linha evolutiva", linhaEvolutiva(jogo, p), h("p", { class: "vazio" }, `${p.nome} não evolui.`)), captura(jogo, p), vantagens(jogo, p),
        jogo.geracao > 1 ? quadro("Itens que carrega selvagem", p.itensSelvagem.length
          ? h("ul", { class: "carrega" }, p.itensSelvagem.map((x) => h("li", {}, icone(jogo, x.item), jogo.itens[x.item].nome, h("b", {}, pct(x.chance)))))
          : h("p", {}, "Nenhum.")) : null,
        quadro("Minhas anotações", texto, estado)))].filter(Boolean));
  surgir(corpo.querySelectorAll(".dados > *"), { passo: 45, x: 18, y: 0 });
  surgir(corpo.querySelectorAll(".alerta, .evolucao, .colunas .quadro"), { passo: 50, y: 20 });
  surgir(corpo.querySelectorAll(".evolucao :is(.forma, .como)"), { passo: 70, x: -16, y: 0 });
  encher(corpo.querySelectorAll(".stat i"));
}
