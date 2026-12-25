// app/web/js/menu.js

import { inclinar, surgir, transicao } from "./animar.js";
import { importar, mudarStatus, statusDe } from "./estado.js";
import { avisar, buscarJson, h } from "./util.js";

const STATUS = [["", "Sem status"], ["zerei", "Zerei"], ["jogando", "Jogando"], ["vou", "Vou jogar"], ["nao", "Não vou jogar"]];
const GERACOES = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"];
let filtro = null;

/** Mostra a versão e acompanha o download da próxima, que entra quando o app for reaberto. */
let espera = 0;
async function acompanharVersao(el) {
  const a = await buscarJson("/api/atualizacao").catch(() => null);
  if (!a || !el.isConnected) return;
  el.classList.toggle("nova", a.situacao === "pronta");
  const texto = a.situacao === "pronta" ? `Versão ${a.nova} pronta. Feche e abra o app para usar.`
    : a.situacao === "baixando" ? `Versão ${a.versao}. Baixando a ${a.nova}…` : a.situacao === "erro" ? `Versão ${a.versao}. Não consegui procurar atualização.`
    : a.versao ? `Versão ${a.versao}` : "";
  if (el.firstChild?.data !== texto) {
    const denovo = h("button", { class: "botao pequeno", type: "button", title: a.erro ?? "", onclick: async () => {
      denovo.disabled = true;
      await fetch("/api/procurar", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
      acompanharVersao(el);
    } }, "Tentar de novo");
    el.replaceChildren(texto, ...(a.situacao === "erro" ? [" ", denovo] : []));
  }
  clearTimeout(espera);
  if (!["pronta", "desenvolvimento"].includes(a.situacao)) espera = setTimeout(() => acompanharVersao(el), !a.versao || ["procurando", "baixando"].includes(a.situacao) ? 2000 : 30000);
}

function cartao(jogo, redesenhar) {
  const s = statusDe(jogo);
  const capa = jogo.capa
    ? h("img", { src: `/dados/capas/${jogo.capa}`, alt: "", loading: "lazy" })
    : h("span", { class: "sem-capa" }, jogo.nome);
  return h("article", { class: `jogo s-${s || "sem"}`, style: { "--cor": jogo.cor, "--nome": `jogo-${jogo.id}` } },
    jogo.pronto
      ? inclinar(h("a", { class: "capa", href: `#/${jogo.id}/mapa`, "aria-label": `Abrir ${jogo.nome}` }, capa))
      : h("div", { class: "capa" }, capa),
    h("h4", {}, jogo.nome.replace("Pokémon ", "")),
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
    const chip = (v, n, q) => h("button", { type: "button", "aria-pressed": String(filtro === v), onclick: () => { filtro = v; raiz.classList.add("filtrando"); transicao(redesenhar).finally(() => setTimeout(() => raiz.classList.remove("filtrando"), 400)); } }, n, h("small", {}, q));
    const entrada = h("input", { type: "file", accept: ".json,application/json", hidden: true, onchange: (e) => aoImportar(e, redesenhar) });
    const estante = (pronto) => {
      const lista = grupos.map((g) => [g, g.jogos.filter((j) => passa(j) && Boolean(j.pronto) === pronto)]).filter(([, js]) => js.length);
      return lista.length ? h("div", { class: "grupos" }, lista.map(([g, js]) => h("section", { class: "grupo" },
        h("h3", {}, g.grupo, h("small", {}, `Geração ${GERACOES[g.geracao]}`)),
        h("div", { class: "jogos" }, js.map((j) => cartao(j, redesenhar)))))) : null;
    };
    const [prontos, depois] = [estante(true), estante(false)];
    raiz.replaceChildren(
      h("header", { class: "menu-topo" },
        h("div", {}, h("h1", {}, "Meus jogos Pokémon"), versao),
        h("div", { class: "acoes" },
          h("a", { class: "botao", href: "/api/exportar", download: "" }, "Exportar backup"),
          h("button", { class: "botao", type: "button", onclick: () => entrada.click() }, "Importar backup"), entrada)),
      h("div", { class: "chips", role: "group", "aria-label": "Filtrar por status" },
        chip(null, "Todos", todos.length), STATUS.slice(1).map(([v, n]) => chip(v, n, conta(v))), chip("", "Sem status", conta(""))),
      h("main", {}, prontos ?? "", depois ? h("section", { class: "em-breve" }, h("h2", {}, "Em breve"), depois) : "",
        prontos || depois ? "" : h("p", { class: "vazio" }, "Nenhum jogo com esse status.")));
  };
  redesenhar();
  surgir(raiz.querySelectorAll(".jogo"), { passo: 35, y: 24, ate: 20 });
  setTimeout(() => acompanharVersao(versao));
  return raiz;
}
