// app/web/js/menu.js

import { importar, mudarStatus, statusDe } from "./estado.js";
import { avisar, buscarJson, h } from "./util.js";

const STATUS = [["", "Sem status"], ["zerei", "Zerei"], ["jogando", "Jogando"], ["vou", "Vou jogar"], ["nao", "Não vou jogar"]];
const GERACOES = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"];
let filtro = null;

/** Mostra a versão e acompanha o download da próxima, que entra quando o app for reaberto. */
async function acompanharVersao(el) {
  const a = await buscarJson("/api/atualizacao").catch(() => null);
  if (!a || !el.isConnected) return;
  el.classList.toggle("nova", a.situacao === "pronta");
  el.textContent = a.situacao === "pronta" ? `Versão ${a.nova} pronta. Feche e abra o app para usar.`
    : a.situacao === "baixando" ? `Versão ${a.versao}. Baixando a ${a.nova}…` : a.versao ? `Versão ${a.versao}` : "";
  if (!a.versao || ["procurando", "baixando"].includes(a.situacao)) setTimeout(() => acompanharVersao(el), 2000);
}

function cartao(jogo, redesenhar) {
  const s = statusDe(jogo);
  const capa = jogo.capa
    ? h("img", { src: `/dados/capas/${jogo.capa}`, alt: "", loading: "lazy" })
    : h("span", { class: "sem-capa" }, jogo.nome);
  return h("article", { class: `jogo s-${s || "sem"}${jogo.pronto ? " pronto" : ""}` },
    jogo.pronto
      ? h("a", { class: "capa", href: `#/${jogo.id}/mapa`, "aria-label": `Abrir ${jogo.nome}` }, capa)
      : h("div", { class: "capa" }, capa, h("span", { class: "em-breve" }, "Em breve")),
    h("h3", {}, jogo.nome.replace("Pokémon ", "")),
    h("select", {
      "aria-label": `Status de ${jogo.nome}`,
      onchange: (e) => { mudarStatus(jogo, e.target.value); redesenhar(); },
    }, STATUS.map(([v, n]) => h("option", { value: v, selected: v === s }, n))));
}

async function aoImportar(e, redesenhar) {
  const arq = e.target.files[0];
  e.target.value = "";
  if (!arq || !confirm(`Trocar todo o progresso atual pelo de "${arq.name}"? Uma cópia do atual fica em progresso/backups.`)) return;
  try {
    await importar(await arq.text());
    redesenhar();
    avisar("Backup importado.");
  } catch (erro) {
    avisar(`Não importei: ${erro.message}`, true);
  }
}

export function telaMenu(grupos) {
  const raiz = h("div", { class: "menu" });
  const versao = h("p", { class: "versao", role: "status" });
  const redesenhar = () => {
    const todos = grupos.flatMap((g) => g.jogos);
    const conta = (v) => todos.filter((j) => statusDe(j) === v).length;
    const passa = (j) => filtro === null || statusDe(j) === filtro;
    const chip = (v, n, q) => h("button", { type: "button", "aria-pressed": String(filtro === v), onclick: () => { filtro = v; redesenhar(); } }, n, h("small", {}, q));
    const entrada = h("input", { type: "file", accept: ".json,application/json", hidden: true, onchange: (e) => aoImportar(e, redesenhar) });
    const lista = grupos.map((g) => [g, g.jogos.filter(passa)]).filter(([, js]) => js.length);
    raiz.replaceChildren(
      h("header", { class: "menu-topo" },
        h("div", {}, h("h1", {}, "Meus jogos Pokémon"), h("p", {}, "Escolha um jogo para abrir o mapa e a Pokédex."), versao),
        h("div", { class: "acoes" },
          h("a", { class: "botao", href: "/api/exportar", download: "" }, "Exportar backup"),
          h("button", { class: "botao", type: "button", onclick: () => entrada.click() }, "Importar backup"), entrada)),
      h("div", { class: "chips", role: "group", "aria-label": "Filtrar por status" },
        chip(null, "Todos", todos.length), STATUS.slice(1).map(([v, n]) => chip(v, n, conta(v))), chip("", "Sem status", conta(""))),
      lista.length
        ? h("main", { class: "grupos" }, lista.map(([g, js]) => h("section", { class: "grupo" },
          h("h2", {}, g.grupo, h("small", {}, `Geração ${GERACOES[g.geracao]}`)),
          h("div", { class: "jogos" }, js.map((j) => cartao(j, redesenhar))))))
        : h("p", { class: "vazio" }, "Nenhum jogo com esse status."));
  };
  redesenhar();
  setTimeout(() => acompanharVersao(versao));
  return raiz;
}
