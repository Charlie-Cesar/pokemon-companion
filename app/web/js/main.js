// app/web/js/main.js

import { transicao, viaja } from "./animar.js";
import { carregar } from "./estado.js";
import { telaMapa } from "./mapa.js";
import { telaMenu } from "./menu.js";
import { telaPokedex } from "./pokedex.js";
import { telaPokemon } from "./pokemon.js";
import { buscarJson, h } from "./util.js";

const app = document.getElementById("app");
const jogosCarregados = {};
let grupos;
let limpar = null;
let vez = 0;
let anterior = null; // de onde se veio, para o sprite ou a capa viajar de volta

async function carregarJogo(id) {
  if (!jogosCarregados[id]) {
    const base = `/dados/${id}/`;
    const [mapas, { lista: pokemon, parentes, eficacia }, golpes, itens, notas] = await Promise.all(
      ["mapas", "pokemon", "golpes", "itens", "notas"].map((n) => buscarJson(`${base}${n}.json`)));
    const info = grupos.flatMap((g) => g.jogos).find((j) => j.id === id);
    const indice = (l) => Object.fromEntries(l.map((p) => [p.id, p]));
    jogosCarregados[id] = {
      geracao: 3, id, info, mapas, pokemon, eficacia, golpes, itens, notas, ...mapas.jogo,
      img: `/dados/${mapas.jogo.imagens}/img/`, // versões irmãs dividem as imagens
      porId: indice(pokemon),
      arvore: indice([...pokemon, ...parentes]), // inclui evoluções que não entram na lista do jogo
      mapaPorId: Object.fromEntries(mapas.mapas.map((m) => [m.id, m])),
    };
  }
  return jogosCarregados[id];
}

function topo(jogo, aba) {
  const link = (nome, rota) => h("a", { href: `#/${jogo.id}/${rota}`, "aria-current": aba === rota ? "page" : null }, nome);
  return h("header", { class: "topo" },
    h("a", { class: "voltar", href: "#/" }, "← Jogos"),
    h("img", { src: `/dados/capas/${jogo.info.capa}`, alt: "" }),
    h("h1", {}, jogo.info.nome),
    h("nav", {}, link("Mapa", "mapa"), link("Pokédex", "pokedex")));
}

async function navegar() {
  const minhaVez = ++vez;
  const [id, tela, alvo, extra] = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  try {
    grupos ??= await buscarJson("/dados/jogos.json");
    const jogo = id ? await carregarJogo(id) : null;
    if (minhaVez !== vez) return;
    const veio = anterior;
    anterior = { id, tela, alvo };
    if (tela === "pokemon") viaja(document.querySelector(`.poke a[href="#/${id}/pokemon/${alvo}"] img`), "sprite");
    else if (id && !veio?.id) viaja(document.querySelector(`.capa[href="#/${id}/mapa"] img`), "capa");
    else viaja(null);
    document.documentElement.dataset.indo = !id || (tela !== "pokemon" && veio?.tela === "pokemon") ? "volta" : "vai";
    const trocar = veio ? transicao : (f) => f(); // na abertura não há de onde vir
    await trocar(() => {
      if (minhaVez !== vez) return;
      montar(jogo, tela, alvo, extra);
      if (tela === "pokedex" && veio?.tela === "pokemon" && veio.id === id) viaja(document.querySelector(`.poke a[href="#/${id}/pokemon/${veio.alvo}"] img`), "sprite");
      else if (!id && veio?.id) viaja(document.querySelector(`.capa[href="#/${veio.id}/mapa"] img`), "capa");
    });
  } catch (e) {
    if (minhaVez !== vez) return;
    app.replaceChildren(h("main", { class: "tela" }, h("div", { class: "quadro" },
      h("h2", {}, "Não consegui abrir esta tela"), h("p", {}, e.message), h("a", { href: "#/" }, "Voltar aos jogos"))));
  }
}

function montar(jogo, tela, alvo, extra) {
  limpar?.();
  limpar = null;
  app.replaceChildren();
  window.scrollTo(0, 0);
  document.body.classList.toggle("inicio", !jogo);
  if (jogo) {
    document.documentElement.style.setProperty("--cor", jogo.info.cor);
    document.documentElement.style.setProperty("--cor-fundo", jogo.info.fundo ?? ""); // vazio remove
  }
  document.querySelector("meta[name=theme-color]").content = getComputedStyle(document.body).backgroundColor;
  if (!jogo) {
    document.title = "Pokémon Companion";
    app.append(telaMenu(grupos));
    return;
  }
  if (tela === "pokemon" && !jogo.porId[alvo]) tela = "pokedex"; // não existe neste jogo
  document.title = `${jogo.info.nome} · Pokémon Companion`;
  const corpo = h("main", { class: tela === "mapa" ? "tela-mapa" : "tela" });
  app.append(topo(jogo, tela === "pokemon" ? "pokedex" : tela), corpo);
  if (tela === "pokedex") telaPokedex(corpo, jogo);
  else if (tela === "pokemon") telaPokemon(corpo, jogo, jogo.porId[alvo]);
  else limpar = telaMapa(corpo, jogo, alvo, extra);
}

try {
  await carregar();
  new EventSource("/api/aberta"); // avisa o servidor enquanto esta aba existir
  window.addEventListener("hashchange", navegar);
  await navegar();
} catch (e) {
  app.replaceChildren(h("main", { class: "tela" }, h("div", { class: "quadro" }, h("h2", {}, "Não consegui ler seu progresso"), h("p", {}, e.message))));
}
