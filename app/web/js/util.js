// app/web/js/util.js

import { calmo } from "./animar.js";

/** Cria um elemento. Textos entram sempre como texto, nunca como HTML. */
export function h(tag, props = {}, ...filhos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "style") for (const [p, x] of Object.entries(v)) el.style.setProperty(p, x);
    else if (k in el && !["list", "for"].includes(k)) el[k] = v;
    else el.setAttribute(k, v);
  }
  el.append(...filhos.flat(Infinity).filter((f) => f !== null && f !== undefined && f !== false));
  return el;
}

export const FASES = { posgame: "Pós-jogo", evento: "Só por evento", troca: "Precisa de troca", fora: "Não tem neste jogo" };
export const juntar = (l, ultimo = " e ") => l.join(", ").replace(/, ([^,]*)$/, `${ultimo}$1`);
export const semAcento = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
export const numero = (n) => `#${String(n).padStart(3, "0")}`;
export const niveis = (l) => (l.min === l.max ? `Nv. ${l.min}` : `Nv. ${l.min} a ${l.max}`);
export const pct = (n) => `${String(n).replace(".", ",")}%`;
const TIPOS = { normal: "Normal", fighting: "Lutador", flying: "Voador", poison: "Venenoso", ground: "Terrestre", rock: "Pedra", bug: "Inseto", ghost: "Fantasma", steel: "Aço", fire: "Fogo", water: "Água", grass: "Planta", electric: "Elétrico", psychic: "Psíquico", ice: "Gelo", dragon: "Dragão", dark: "Sombrio" };
export const nomeTipo = (t) => TIPOS[t.toLowerCase()] ?? "???";

export const tipoTag = (t) => h("span", { class: `tipo t-${t.toLowerCase()}` }, nomeTipo(t));

/** Cores da placa atrás do sprite: --t1 e --t2, do primeiro e do segundo tipo. */
const CORES_TIPO = { normal: "#8f8d74", fighting: "#a62b24", flying: "#6a5bb5", poison: "#8a3a8a", ground: "#a88436", rock: "#7d6c26", bug: "#66750f", ghost: "#5c4a80", steel: "#7c7c9c", fire: "#c8580f", water: "#2f62c4", grass: "#3a7a26", electric: "#c09a00", psychic: "#c22b5b", ice: "#2b9a9a", dragon: "#5a2bd0", dark: "#6b5546" };
export function corTipos(tipos) {
  const [a, b = a] = tipos.map((t) => CORES_TIPO[t.toLowerCase()] ?? CORES_TIPO.normal);
  return { "--t1": a, "--t2": b };
}

const ultimas = {}; // para a barra andar do valor anterior até o novo
export function barra(feito, total, rotulo) {
  const largura = `${total ? (feito / total) * 100 : 0}%`;
  const cheia = h("i", { style: { width: largura } });
  if (!calmo()) cheia.animate([{ width: ultimas[rotulo] ?? "0%" }, { width: largura }], { duration: 500, easing: "ease-out" });
  ultimas[rotulo] = largura;
  return h("div", { class: "barra-linha" },
    h("div", { class: "barra", role: "progressbar", "aria-label": rotulo, "aria-valuemin": 0, "aria-valuemax": total, "aria-valuenow": feito },
      cheia),
    h("b", {}, `${feito} / ${total}`));
}

let relogio;
export function avisar(texto, erro = false) {
  const el = document.getElementById("aviso");
  el.textContent = texto;
  el.className = erro ? "erro visivel" : "visivel";
  clearTimeout(relogio);
  relogio = setTimeout(() => { el.className = ""; }, erro ? 8000 : 2500);
}

export async function buscarJson(url) {
  const r = await fetch(url);
  const d = await r.json();
  if (!r.ok) throw new Error(d.erro || `Erro ${r.status}`);
  return d;
}
