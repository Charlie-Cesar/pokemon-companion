// app/web/js/pokedex.js

import { capturar, evoluir, surgir } from "./animar.js";
import { marca, marcar, obtido } from "./estado.js";
import { barra, corTipos, FASES, h, juntar, nomeTipo, numero, semAcento, tipoTag } from "./util.js";

const SECOES = ["regional", "historia", "posgame"];
const filtros = { busca: "", situacao: "", tipo: "", versao: "", forma: "", fase: "" };
const QUANTAS = { 2: "duas", 3: "três" };
const mostrarFora = {}; // por jogo: mostrar também quem não existe nele
let ultimoJogo = null;
let rolagem = 0;

const comFora = (jogo) => mostrarFora[jogo.id] ?? jogo.mostrarFora;
export const visiveis = (jogo) => jogo.pokemon.filter((p) => p.fase !== "fora" || comFora(jogo));

const FORMA_FIXA = { "Troca com NPC": "troca", Presente: "presente", Inicial: "presente", Ovo: "presente", "Batalha única": "unica", Errante: "unica" };

/** Só vem de ovo: não aparece, não é dado e não evolui de ninguém. */
export const soOvo = (p) => p.fase !== "fora" && !p.locais.length && !p.fixos.length && !p.anterior;

/** Formas de obter no próprio jogo. */
function formas(p) {
  if (p.fase === "fora") return ["fora"];
  const f = p.fixos.map((x) => FORMA_FIXA[x.forma]);
  if (p.locais.length) f.push("selvagem");
  if (p.anterior) f.push("evolucao");
  if (soOvo(p)) f.push("ovo");
  return f;
}

export function tagVersoes(jogo, p) {
  if (p.versoes.length === jogo.versoes.length) return h("span", { class: "versoes todas" }, juntar(jogo.versoes));
  if (!p.versoes.length) return h("span", { class: "versoes parcial" }, `Em nenhuma das ${QUANTAS[jogo.versoes.length]}`);
  const fora = jogo.versoes.filter((v) => !p.versoes.includes(v));
  return h("span", { class: "versoes parcial", title: `Não aparece em ${fora.join(" nem em ")}` }, `Só ${juntar(p.versoes)}`);
}

/** Etiqueta para quem não dá para ter durante a história. */
export const tagFase = (p) => (p.fase === "historia" ? null : h("span", { class: `selo ${p.fase}` }, FASES[p.fase]));

export function botoesMarca(jogo, p, aoMudar) {
  const b = (qual, texto) => {
    const el = h("button", { type: "button", class: `marca ${qual}`, "aria-pressed": String(marca(jogo.id, p.id, qual)) }, texto);
    el.addEventListener("click", () => {
      const novo = !marca(jogo.id, p.id, qual);
      marcar(jogo.id, p.id, qual, novo);
      el.setAttribute("aria-pressed", String(novo));
      const cartao = el.closest(".poke");
      for (const x of [el, cartao]) x?.classList.toggle("agora", novo);
      if (novo) (qual === "capturei" ? capturar : evoluir)(cartao?.querySelector(".placa") ?? el.closest(".ficha")?.querySelector("figure"));
      aoMudar?.();
    });
    return el;
  };
  return h("div", { class: "marcas" }, b("capturei", "Capturei"), p.anterior ? b("evolui", "Evoluí") : null);
}

export function telaPokedex(corpo, jogo) {
  if (ultimoJogo !== jogo.id) { // os filtros de um jogo não valem no outro
    for (const k of Object.keys(filtros)) filtros[k] = "";
    rolagem = 0;
    ultimoJogo = jogo.id;
  }
  const { secoes } = jogo.notas;
  const todos = visiveis(jogo);
  const fora = jogo.pokemon.filter((p) => p.fase === "fora").length;
  const contagem = h("p", { class: "contagem", role: "status" });
  const partes = SECOES.map((id, i) => {
    const lista = todos.filter((p) => p.secao === id);
    const parte = { lista, progresso: h("div"), grade: h("div", { class: "grade" }), nenhum: h("p", { class: "vazio", hidden: true }, "Nenhum com esses filtros.") };
    parte.el = h("section", { class: "secao" }, h("div", { class: "secao-topo" }, h("h2", {}, `${i + 1}. ${secoes[id].titulo}`), lista.length ? parte.progresso : null),
      lista.length ? [h("p", {}, secoes[id].texto), parte.nenhum, parte.grade] : h("p", { class: "secao-vazia" }, secoes[id].vazia));
    return parte;
  });

  const passaVersao = (p) => {
    const [regra, v] = filtros.versao.split(" ");
    return { todas: p.versoes.length === jogo.versoes.length, so: p.versoes.join() === v, sem: !p.versoes.includes(v) }[regra];
  };
  const passa = (p) => {
    const q = semAcento(filtros.busca.trim());
    const tem = obtido(jogo.id, p.id);
    return (!q || semAcento(p.nome).includes(q) || String(p.regional ?? "").padStart(3, "0").includes(q) || String(p.nacional).includes(q))
      && (!filtros.situacao || (filtros.situacao === "tenho") === tem)
      && (!filtros.tipo || p.tipos.includes(filtros.tipo))
      && (!filtros.versao || passaVersao(p))
      && (!filtros.forma || formas(p).includes(filtros.forma))
      && (!filtros.fase || p.fase === filtros.fase);
  };
  const atualizarProgresso = () => {
    for (const { lista, progresso } of partes) progresso.replaceChildren(barra(lista.filter((p) => obtido(jogo.id, p.id)).length, lista.length, "Pokémon obtidos"));
  };

  const cartao = (p) => {
    const el = h("article", { class: `poke${obtido(jogo.id, p.id) ? " tenho" : ""}` },
      h("a", { href: `#/${jogo.id}/pokemon/${p.id}` },
        h("span", { class: "num" }, numero(p.regional ?? p.nacional)),
        h("span", { class: "placa", style: corTipos(p.tipos) }, h("img", { src: `${jogo.img}pokemon/${p.img}_normal.png`, alt: "", width: 128, height: 128, loading: "lazy" })),
        h("h3", {}, p.nome)),
      h("div", { class: "tipos" }, p.tipos.map(tipoTag)), tagVersoes(jogo, p), p.secao === "posgame" && p.fase === "posgame" ? null : tagFase(p),
      botoesMarca(jogo, p, () => { el.classList.toggle("tenho", obtido(jogo.id, p.id)); atualizarProgresso(); }));
    return el;
  };
  const desenhar = () => {
    let total = 0;
    for (const { lista, grade, nenhum } of partes) {
      const vistos = lista.filter(passa);
      total += vistos.length;
      nenhum.hidden = vistos.length > 0;
      grade.replaceChildren(...vistos.map(cartao));
    }
    contagem.textContent = total === todos.length ? "" : `${total} de ${todos.length} Pokémon`;
  };
  const selecao = (chave, rotulo, opcoes) => h("label", {}, rotulo,
    h("select", { onchange: (e) => { filtros[chave] = e.target.value; desenhar(); surgir(corpo.querySelectorAll(".poke"), { passo: 10, ate: 28 }); } },
      opcoes.map(([v, n]) => h("option", { value: v, selected: filtros[chave] === v }, n))));
  const tipos = [...new Set(todos.flatMap((p) => p.tipos))].sort();

  corpo.append(...[
    h("div", { class: "filtros" },
      h("label", { class: "busca" }, "Buscar", h("input", { type: "search", placeholder: "Nome ou número", value: filtros.busca, oninput: (e) => { filtros.busca = e.target.value; desenhar(); } })),
      selecao("situacao", "Situação", [["", "Todos"], ["falta", "Faltando"], ["tenho", "Obtidos"]]),
      selecao("tipo", "Tipo", [["", "Todos"], ...tipos.map((t) => [t, nomeTipo(t)])]),
      selecao("versao", "Exclusividade", [["", "Todas"], ["todas", `Nas ${QUANTAS[jogo.versoes.length]} versões`], [`so ${jogo.versao}`, `Só no ${jogo.versao}`],
        ...jogo.versoes.filter((v) => (v === jogo.versao ? comFora(jogo) : jogo.versoes.length > 2)).map((v) => [`sem ${v}`, `Não tem no ${v}`])]),
      selecao("forma", "Como obter", [["", "Todas"], ["selvagem", "Selvagem"], ["evolucao", "Evolução"], ["presente", "Presente"], ["unica", "Encontro único"], ["troca", "Troca com NPC"], ...(jogo.geracao > 1 ? [["ovo", "Só por ovo"]] : []), ...(comFora(jogo) ? [["fora", "Só trazendo de fora"]] : [])]),
      selecao("fase", "Quando", [["", "Sempre"], ["historia", "Durante a história"], ...Object.entries(FASES).filter(([k]) => k !== "fora" || comFora(jogo))])),
    fora ? h("label", { class: "mostrar-fora" }, h("input", { type: "checkbox", checked: comFora(jogo), onchange: (e) => {
      mostrarFora[jogo.id] = e.target.checked;
      if (filtros.forma === "fora") filtros.forma = "";
      if (filtros.fase === "fora") filtros.fase = "";
      corpo.replaceChildren();
      telaPokedex(corpo, jogo);
    } }), `Mostrar os ${fora} que não existem no ${jogo.versao}`) : null,
    contagem, ...partes.map((x) => x.el)].filter(Boolean));
  atualizarProgresso();
  desenhar();
  window.scrollTo(0, rolagem);
  if (!rolagem) surgir(corpo.querySelectorAll(".poke"), { passo: 22, y: 26, ate: 28 });
  corpo.onclick = (e) => { if (e.target.closest(".poke a")) rolagem = window.scrollY; };
}
